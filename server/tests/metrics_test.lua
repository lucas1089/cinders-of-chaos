-- Run from the server/ folder: luajit tests/metrics_test.lua (or lua5.3; CI runs both)
-- Progress metrics (O253): level bands, buckets, the in-memory counters and their flush SQL, the churn SQL and rows,
-- area naming, the milestone mask, the exclusion of tester bots and staff, privacy (no name reaches a counter), the
-- O751 gold sinks (Chaos.pay and Chaos.goldSink), and metrics.lua against a mocked engine (login -> death -> advance -> logout -> flush -> shutdown). All data is synthetic.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
SKILL_LEVEL = 8
dofile("data/scripts/chaos/chaos_constants.lua")
local cfg = dofile("data/scripts/chaos/metrics_config.lua")
dofile("data/scripts/chaos/metrics_core.lua")
local M = ChaosMetrics

local failures, count = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

-- ---------------------------------------------------------------- bands
local e = cfg.bands
eq(M.bandOf(1, e), "1-5", "level 1")
eq(M.bandOf(5, e), "1-5", "level 5")
eq(M.bandOf(6, e), "6-10", "level 6")
eq(M.bandOf(30, e), "26-30", "level 30")
eq(M.bandOf(31, e), "31-40", "level 31")
eq(M.bandOf(900, e), "701-900", "level 900")
eq(M.bandOf(901, e), "901+", "level 901")
eq(M.bandOf(5000, e), "901+", "level 5000")
eq(M.bandOf(0, e), "1-5", "level 0 counts as 1")
eq(M.bandOf("12", e), "11-15", "a numeric string")
eq(M.bandOf(7, {10, 20}), "1-10", "custom edges")
eq(M.bandOf(25, {10, 20}), "21+", "custom edges, open band")
for i = 2, #e do check(e[i] > e[i - 1], "bands ascend at " .. i) end
eq(M.bandCaseSql("`level`", {5, 10}), "CASE WHEN `level` <= 5 THEN 1 WHEN `level` <= 10 THEN 2 ELSE 3 END", "band CASE")

-- ---------------------------------------------------------------- buckets
eq(M.bucketLabel(0, cfg.sessionBuckets), "5", "0 minutes")
eq(M.bucketLabel(5, cfg.sessionBuckets), "5", "5 minutes (upper limit inclusive)")
eq(M.bucketLabel(6, cfg.sessionBuckets), "10", "6 minutes")
eq(M.bucketLabel(480, cfg.sessionBuckets), "480", "480 minutes")
eq(M.bucketLabel(481, cfg.sessionBuckets), "inf", "481 minutes")
eq(M.sessionMinutes(59), 0, "59 s")
eq(M.sessionMinutes(125), 2, "125 s")
eq(M.sessionMinutes(-5), 0, "negative")
-- onlinetime: a clock value the stock engine added is no time played (src-patch 0095; seen in a client 2026-11-26)
eq(M.onlineBase(600, cfg), 600, "onlinetime 600 s is 600 s played")
eq(M.onlineBase(0, cfg), 0, "onlinetime 0")
eq(M.onlineBase(cfg.onlineSane - 1, cfg), cfg.onlineSane - 1, "just below the clock limit")
eq(M.onlineBase(1795718727, cfg), nil, "the value of the 258 s session seen in the client: a clock, unknown")
eq(M.onlineBase(cfg.onlineSane, cfg), nil, "the limit itself is a clock")
eq(M.onlineBase(nil, cfg), nil, "no value")
eq(M.onlineBase(-3, cfg), nil, "negative")
do
	local q = M.repairOnlineSql(cfg)
	check(q:find("^UPDATE `players` SET `onlinetime` = ") ~= nil, "repair: one UPDATE of players")
	check(q:find("WHERE `onlinetime` >= 946684800", 1, true) ~= nil, "repair: only the clock rows")
	check(q:find("CAST(`lastlogout` AS SIGNED) - CAST(`lastlogin` AS SIGNED)", 1, true) ~= nil, "repair: the last session, signed")
	check(q:find("BETWEEN 0 AND 946684799", 1, true) ~= nil and q:find("ELSE 0 END", 1, true) ~= nil,
		"repair: below 0 or a clock again gives 0, so a second run changes nothing")
	-- the rule on the two characters of the client run (2026-11-26), both one session
	local function repaired(lastlogin, lastlogout)
		local d = lastlogout - lastlogin
		if lastlogin > 0 and d >= 0 and d <= cfg.onlineSane - 1 then return d end
		return 0
	end
	eq(repaired(1795717707, 1795717779), 72, "Tester Nova of the run: its 72 s session (it read 1795717779)")
	eq(repaired(1795717836, 1795718094), 258, "Tester Nyx of the run: its 258 s session (it read 1795718727)")
	eq(repaired(0, 1795718094), 0, "no last login: 0")
	eq(repaired(1795718094, 1795717836), 0, "online now or a logout before the login: 0")
	eq(M.repairOnlineSql({onlineSane = cfg.onlineSane, repairOnline = false}), nil, "repair off")
end

-- ---------------------------------------------------------------- who counts
eq(M.suppress(0, cfg), 0, "suppress: zero stays zero")
eq(M.suppress(1, cfg), "<5", "suppress: 1")
eq(M.suppress(4, cfg), "<5", "suppress: 4")
eq(M.suppress(5, cfg), 5, "suppress: 5 is shown")
eq(M.suppress(1234, cfg), 1234, "suppress: large")
eq(cfg.minShown, 5, "minShown")
check(M.eligible(1, false, cfg), "a player counts")
check(M.eligible(0, false, cfg), "group 0 counts")
check(not M.eligible(2, false, cfg), "group 2 (staff) does not")
check(not M.eligible(6, false, cfg), "group 6 does not")
check(not M.eligible(1, true, cfg), "a tester bot does not")

-- ---------------------------------------------------------------- names, areas
eq(M.killerName("monster", "Dragon", cfg), "Dragon", "a monster")
eq(M.killerName("monster", "Dragon\n\1x", cfg), "Dragon  x", "control characters cut")
eq(M.killerName("monster", string.rep("a", 100), cfg), string.rep("a", cfg.nameMax), "long names cut")
eq(M.killerName("player", "Aldric", cfg), cfg.killerPlayer, "a player is never named")
eq(M.killerName("summon", "Skeleton", cfg), cfg.killerSummon, "a summon")
eq(M.killerName("other", nil, cfg), cfg.killerOther, "unknown")
eq(M.killerName("monster", "", cfg), cfg.killerOther, "empty monster name")
local spots = {{name = "Ember Caves", x = 100, y = 100, z = 7}, {name = "Frost Hold", x = 150, y = 100, z = 7},
	{name = "Deep Mine", x = 100, y = 100, z = 9}}
eq(M.areaFor({x = 110, y = 95, z = 7}, nil, spots, cfg), "Ember Caves", "near a hunt")
eq(M.areaFor({x = 140, y = 100, z = 7}, nil, spots, cfg), "Frost Hold", "the nearer of two")
eq(M.areaFor({x = 100, y = 100, z = 9}, nil, spots, cfg), "Deep Mine", "same floor only")
eq(M.areaFor({x = 100, y = 100, z = 8}, nil, spots, cfg), "Outside hunts, floor 8", "another floor")
eq(M.areaFor({x = 300, y = 100, z = 7}, nil, spots, cfg), "Outside hunts, floor 7", "too far")
eq(M.areaFor({x = 100, y = 100, z = 7}, "Arena", spots, cfg), "Arena", "an instance wins")
eq(M.areaFor({x = 100, y = 100, z = 7}, nil, nil, cfg), "Outside hunts, floor 7", "no spots")

-- ---------------------------------------------------------------- counters and flush
local st = M.newState()
check(M.add(st, "death_area", "Ember Caves", "6-10", 1, cfg), "add")
M.add(st, "death_area", "Ember Caves", "6-10", 1, cfg)
M.add(st, "death_area", "Ember Caves", "11-15", 1, cfg)
M.add(st, "session1", "10", "", 1, cfg)
eq(st.keys, 3, "three keys")
local rows = M.rows(st)
eq(#rows, 3, "three rows")
eq(rows[1].kind .. rows[1].k1 .. rows[1].k2 .. rows[1].n, "death_areaEmber Caves11-151", "sorted, first row")
eq(rows[2].n, 2, "two deaths summed")
local esc = function(s) return "'" .. s:gsub("'", "''") .. "'" end
local q = M.flushSql(st, "chaos_progress_metrics", esc)
eq(#q, 1, "one statement")
check(q[1]:find("ON DUPLICATE KEY UPDATE `n` = `n` + VALUES(`n`)", 1, true) ~= nil, "adds on duplicate")
check(q[1]:find("('death_area', 'Ember Caves', '6-10', 2)", 1, true) ~= nil, "row text")
eq(st.keys, 0, "state cleared by the flush")
eq(#M.flushSql(st, "t", esc), 0, "an empty state gives no statement")
local big = M.newState()
for i = 1, 450 do M.add(big, "death_monster", "m" .. i, "1-5", 1, cfg) end
eq(#M.flushSql(big, "t", esc), 3, "450 rows in chunks of 200")
local small = M.newState()
local capCfg = {maxKeys = 2}
check(M.add(small, "a", "1", "", 1, capCfg) and M.add(small, "a", "2", "", 1, capCfg), "under the cap")
check(not M.add(small, "a", "3", "", 1, capCfg), "a new key over the cap is dropped")
check(M.add(small, "a", "1", "", 1, capCfg), "an existing key still counts over the cap")
eq(M.setSql({}, "t", esc), nil, "no rows, no set statement")
check(M.setSql({{kind = "churn", k1 = "1-5", k2 = "gone", n = 4}}, "t", esc):find("`n` = VALUES(`n`)", 1, true) ~= nil, "set statement")
check(M.createSql("t"):find("PRIMARY KEY (`kind`, `k1`, `k2`)", 1, true) ~= nil, "create sql")

-- ---------------------------------------------------------------- churn
local sql = M.churnSql(cfg, 2000000, "NOT EXISTS (SELECT 1 FROM `player_storage` ts)")
check(sql:find("`players`.`group_id` <= 1", 1, true) ~= nil, "staff left out in SQL")
check(sql:find("NOT EXISTS", 1, true) ~= nil, "testers left out in SQL")
check(sql:find("`lastlogin` > 0", 1, true) ~= nil, "never-logged-in left out")
check(sql:find("< " .. (2000000 - 14 * 86400), 1, true) ~= nil, "cutoff is churnDays back")
check(sql:find("GROUP BY `band`", 1, true) ~= nil, "aggregated in SQL")
check(not sql:find("`name`", 1, true) and not sql:find("account_id", 1, true) and not sql:find("lastip", 1, true),
	"the churn query never reads a name, account or IP")
local crows = M.churnRows({{band = 1, gone = 7, active = 3}, {band = 3, gone = 1, active = 0}}, cfg, 2000000)
eq(#crows, 2 * (#cfg.bands + 1) + 2, "every band present plus two meta rows")
eq(crows[1].k1 .. crows[1].k2 .. crows[1].n, "1-5gone7", "band 1 gone")
eq(crows[2].k1 .. crows[2].k2 .. crows[2].n, "1-5active3", "band 1 active")
eq(crows[3].n, 0, "an empty band is 0")
eq(crows[5].k1 .. crows[5].k2 .. crows[5].n, "11-15gone1", "band 3 gone")
eq(crows[#crows - 1].k1 .. crows[#crows - 1].n, "churn_at2000000", "meta churn_at")
eq(crows[#crows].k1 .. crows[#crows].n, "churn_days14", "meta churn_days")

-- ---------------------------------------------------------------- milestones
local c, mask = M.milestonesCrossed(9, 10, 0, cfg)
eq(#c, 1, "10 crossed"); eq(c[1], 10, "milestone 10"); eq(mask, 1, "bit 1")
c, mask = M.milestonesCrossed(9, 10, mask, cfg)
eq(#c, 0, "10 counts once"); eq(mask, 1, "mask unchanged")
c, mask = M.milestonesCrossed(10, 9, mask, cfg)
eq(#c, 0, "a level lost counts nothing")
c, mask = M.milestonesCrossed(20, 60, mask, cfg)
eq(#c, 2, "a jump past 25 and 50"); eq(c[1], 25, "25 first"); eq(c[2], 50, "then 50"); eq(mask, 7, "bits 1-3")
eq(M.maskAtLogin(30, 0, cfg), 3, "at login a level 30 character has 10 and 25 recorded silently")
eq(M.maskAtLogin(1, 0, cfg), 0, "a new character has none")
eq(M.maskAtLogin(499, 0, cfg), 31, "the first five")
c, mask = M.milestonesCrossed(1, 5, -1, cfg)
eq(#c, 0, "an unset storage (-1) reads as 0"); eq(mask, 0, "mask 0")

-- ---------------------------------------------------------------- the engine file against a mock
local registry = {}
function CreatureEvent(name)
	local o = {name = name}
	function o:type(t) self.t = t end
	function o:register() registry[name] = self end
	return o
end
function GlobalEvent(name)
	local o = {name = name}
	function o:type() end
	function o:interval(i) self.i = i end
	function o:register() registry[name] = self end
	return o
end
local queries, tbl = {}, {}
local function apply(q, replace)
	q = q:gsub("\\'", "\2") -- an escaped quote
	for kind, k1, k2, v in q:gmatch("%('([^']*)', '([^']*)', '([^']*)', (%d+)%)") do
		local key = (kind .. "|" .. k1 .. "|" .. k2):gsub("\2", "'")
		tbl[key] = replace and tonumber(v) or (tbl[key] or 0) + tonumber(v)
	end
end
local playersOnline = {onlinetime = {[8] = 7200, [21] = 600}}
local stopRowsMock = {{band = 1, pz = 7, cx = 12, cy = 12, gone = 3}, {band = 2, pz = 7, cx = 13, cy = 12, gone = 2},
	{band = 1, pz = 9, cx = 1, cy = 1, gone = 4}}
local onlineList = {}
Game = {getPlayers = function() return onlineList end}
Player = function(id)
	for _, p in ipairs(onlineList) do
		if p.guid == id or p.name == id then return p end
	end
end
db = {}
function db.escapeString(s) return "'" .. s:gsub("'", "\\'") .. "'" end
function db.query(q)
	queries[#queries + 1] = q
	if q:find("^INSERT") then apply(q, q:find("`n` = VALUES", 1, true) ~= nil) end
	if q:find("^DELETE FROM `chaos_progress_metrics` WHERE `kind` = 'stop'") then
		for k in pairs(tbl) do if k:find("^stop|") then tbl[k] = nil end end
	end
	return true
end
db.asyncQuery = db.query
local results, rid = {}, 0
function db.storeQuery(q)
	queries[#queries + 1] = q
	local list
	local guid = q:match("SELECT `onlinetime` AS `t` FROM `players` WHERE `id` = (%d+)")
	if guid then
		list = {{t = playersOnline.onlinetime[tonumber(guid)] or 0}}
	elseif q:find("FLOOR(", 1, true) then
		list = stopRowsMock
	elseif q:find("GROUP BY `band`", 1, true) then
		list = {{band = 1, gone = 5, active = 2}, {band = 2, gone = 1, active = 1}}
	else
		error("unexpected select " .. q)
	end
	rid = rid + 1
	results[rid] = {list = list, i = 1}
	return rid
end
result = {
	getNumber = function(r, col) return results[r].list[results[r].i][col] end,
	getString = function(r, col) return results[r].list[results[r].i][col] end,
	next = function(r) results[r].i = results[r].i + 1 return results[r].i <= #results[r].list end,
	free = function(r) results[r] = nil end,
}
local clock = 1000000
local realTime = os.time
os.time = function(t) if t then return realTime(t) end return clock end
local function mk(def)
	local c = def
	c.events, c.storage = {}, c.storage or {}
	function c:getId() return self.id end
	function c:getGuid() return self.guid end
	function c:getName() return self.name end
	function c:isPlayer() return self.player == true end
	function c:isMonster() return not self.player end
	function c:getMaster() return self.master end
	function c:getLevel() return self.level end
	function c:getPosition() return self.pos end
	function c:getGroup() local g = self.group return {getId = function() return g end} end
	function c:getLastLoginSaved() return self.lastLogin end
	function c:getGuild() return self.guild end
	function c:getParty() return self.party end
	function c:registerEvent(ev) self.events[ev] = true end
	function c:getStorageValue(k) return self.storage[k] or -1 end
	function c:setStorageValue(k, v) self.storage[k] = v end
	return c
end

Chaos.registerInstance("arena", {label = "Arena", inside = function(p) return p.inArena == true end})
Chaos.testerGuids = {}
dofile("data/scripts/chaos/metrics.lua")
for _, name in ipairs({"ChaosMetricsDeath", "ChaosMetricsAdvance", "ChaosMetricsLogin", "ChaosMetricsLogout",
	"ChaosMetricsKill", "ChaosMetricsStartup", "ChaosMetricsThink", "ChaosMetricsShutdown"}) do
	check(registry[name] ~= nil, "registered " .. name)
end
eq(registry.ChaosMetricsThink.i, 60000, "think interval")
ChaosMetrics.spots = {{name = "Ember Caves", x = 100, y = 100, z = 7}}
registry.ChaosMetricsStartup.onStartup()
ChaosMetrics.spots = {{name = "Ember Caves", x = 100, y = 100, z = 7}} -- (startup read no places file)
do
	local created, repairAt, createAt = false, nil, nil
	for i, q in ipairs(queries) do
		if q:find("CREATE TABLE IF NOT EXISTS `chaos_progress_metrics`", 1, true) then created, createAt = true, createAt or i end
		if q == M.repairOnlineSql(cfg) then repairAt = repairAt or i end
	end
	check(created, "table created at startup")
	check(repairAt ~= nil, "startup repairs the onlinetime clock rows")
end

local newbie = mk({id = 1, guid = 7, name = "Synthetic One", player = true, level = 1, group = 1, lastLogin = 0, pos = {x = 105, y = 100, z = 7}})
local vet = mk({id = 2, guid = 8, name = "Synthetic Two", player = true, level = 40, group = 1, lastLogin = 999, pos = {x = 500, y = 500, z = 7}})
local bot = mk({id = 3, guid = 9, name = "Tester Abc", player = true, level = 8, group = 1, lastLogin = 5, pos = {x = 105, y = 100, z = 7},
	storage = {[Chaos.storage.tester] = 1}})
local gm = mk({id = 4, guid = 10, name = "Staff Morgan", player = true, level = 8, group = 3, lastLogin = 5, pos = {x = 105, y = 100, z = 7}})
local dragon = mk({id = 100, name = "Dragon"})
local wolf = mk({id = 101, name = "War Wolf", master = vet})

for _, p in ipairs({newbie, vet, bot, gm}) do registry.ChaosMetricsLogin.onLogin(p) end
check(newbie.events.ChaosMetricsDeath and newbie.events.ChaosMetricsAdvance and newbie.events.ChaosMetricsLogout, "events registered on the player")
eq(vet.storage[cfg.storage], 3, "login: a level 40 character has 10 and 25 recorded silently")
check(newbie.storage[cfg.storage] == nil, "login: a new character has nothing to mark")
check(bot.storage[cfg.storage] == nil and gm.storage[cfg.storage] == nil, "login: a tester and staff are not touched")
eq(next(ChaosMetrics.sessions) ~= nil and (ChaosMetrics.sessions[3] == nil and ChaosMetrics.sessions[4] == nil), true,
	"no session state for a tester or staff")

local advance = registry.ChaosMetricsAdvance.onAdvance
local death = registry.ChaosMetricsDeath.onDeath
local logout = registry.ChaosMetricsLogout.onLogout
local function key(kind, k1, k2) return tbl[kind .. "|" .. k1 .. "|" .. (k2 or "")] end
local function flushAll()
	clock = clock + cfg.flushSeconds
	registry.ChaosMetricsThink.onThink(60000)
end

-- the new character: 10 minutes to level 12, 40 minutes to level 30, dies there (the first session ends with the death)
clock = clock + 600; newbie.level = 12
advance(newbie, SKILL_LEVEL, 1, 12)
clock = clock + 1800; newbie.level = 30
advance(newbie, SKILL_LEVEL, 12, 30)
eq(newbie.storage[cfg.storage], 3, "mask saved: 10 and 25")
advance(newbie, SKILL_LEVEL, 12, 13) -- not a milestone
advance(newbie, 3, 1, 50) -- a skill, not the level
death(newbie, nil, dragon, nil)
clock = clock + 300
logout(newbie)
-- a level lost and gained again counts once
newbie.level = 24
advance(newbie, SKILL_LEVEL, 24, 26)
-- (the session ended at the logout: nothing more is counted for it)

-- the veteran: a summon kills it, a player kills it, an arena defeat; reaches 50
death(vet, nil, wolf, nil)
death(vet, nil, bot, nil) -- a tester bot as the killer is a player
vet.inArena = true
death(vet, nil, dragon, nil)
vet.inArena = false
vet.level = 60
-- a save inside the session (advance_save) has added this session's time to onlinetime by now: the base read at the
-- login (7200) still counts, not the new row (12200 would give bucket 240)
playersOnline.onlinetime[8] = 12200
advance(vet, SKILL_LEVEL, 40, 60)
logout(vet)

-- tester bot and staff: nothing at all
for _, p in ipairs({bot, gm}) do
	death(p, nil, dragon, nil)
	advance(p, SKILL_LEVEL, 8, 30)
	logout(p)
end
death(dragon, nil, nil, nil) -- a monster's death is no business of the player event
check(next(ChaosMetrics.state.counts) ~= nil, "counters in memory")
do
	-- before the flush only the O437 start day (a meta row written at startup) is in the table
	local only = next(tbl)
	check(only == "meta|retain_since|" and next(tbl, only) == nil, "nothing written before the flush but the retention start day")
	eq(tbl["meta|retain_since|"], ChaosMetrics.today(), "the retention start day is today (server day)")
end
flushAll()
check(next(ChaosMetrics.state.counts) == nil, "memory cleared by the flush")
eq(key("ttl", "10", "10"), 1, "newbie: level 10 after 10 minutes")
eq(key("ttl", "25", "45"), 1, "newbie: level 25 after 40 minutes (bucket 45)")
eq(key("ttl", "50", "180"), 1, "veteran: level 50 after 7200 + 1000 s = 136 min (bucket 180)")
eq(key("ttl", "10", "5"), nil, "no other ttl rows for 10")
eq(key("death_area", "Ember Caves", "26-30"), 1, "death near the hunt")
eq(key("death_monster", "Dragon", "26-30"), 1, "killed by a dragon")
eq(key("death_monster", "Player's summon", "31-40"), 1, "killed by a summon")
eq(key("death_monster", "Player (PvP)", "31-40"), 1, "killed by a player")
eq(key("death_area", "Outside hunts, floor 7", "31-40"), 2, "two deaths outside hunts")
eq(key("death_area", "Arena", "31-40"), 1, "a death in an instance")
eq(key("death_monster", "Dragon", "31-40"), 1, "dragon, arena")
eq(key("session1", "45"), 1, "first session of 2400 s in the 45 minute bucket")
local sessions = 0
for k in pairs(tbl) do if k:find("^session1") then sessions = sessions + 1 end end
eq(sessions, 1, "only the new character has a first session")
local total = 0
for k, v in pairs(tbl) do if k:find("^death_area") then total = total + v end end
eq(total, 4, "4 deaths counted: the tester's and the staff's are left out")

-- a second flush adds, never double counts
local before = key("death_area", "Ember Caves", "26-30")
flushAll()
eq(key("death_area", "Ember Caves", "26-30"), before, "an empty flush changes nothing")
death(newbie, nil, dragon, nil) -- no session any more: not counted
check(next(ChaosMetrics.state.counts) == nil, "a character without a session is not counted")
registry.ChaosMetricsLogin.onLogin(newbie)
death(newbie, nil, dragon, nil)
flushAll()
eq(key("death_area", "Ember Caves", "11-15") or key("death_area", "Ember Caves", "21-25"), 1, "later deaths are added")
eq(key("death_monster", "Dragon", "21-25"), 1, "level 24 is band 21-25")

-- churn: computed once after the start delay, then daily, written as it is (not added)
eq(key("churn", "1-5", "gone"), 5, "churn snapshot written")
eq(key("churn", "1-5", "active"), 2, "churn active")
eq(key("churn", "6-10", "gone"), 1, "churn band 2")
eq(key("churn", "11-15", "gone"), 0, "an empty band is written as 0")
eq(key("meta", "churn_days"), 14, "meta days")
local at = key("meta", "churn_at")
check(at ~= nil and at >= 1000000, "meta time")
clock = clock + cfg.churnEverySeconds
registry.ChaosMetricsThink.onThink(60000)
eq(key("churn", "1-5", "gone"), 5, "the daily snapshot replaces, not adds")
check(key("meta", "churn_at") > at, "meta time moved")

-- shutdown flushes at once (db.query)
registry.ChaosMetricsLogin.onLogin(vet)
death(vet, nil, dragon, nil)
registry.ChaosMetricsShutdown.onShutdown()
eq(key("death_monster", "Dragon", "51-60"), 1, "shutdown flush")


-- ---------------------------------------------------------------- O258: funnel
-- pure helpers
eq(M.dayNumber(0, 0), 0, "day 0")
eq(M.dayNumber(86399, 0), 0, "end of day 0")
eq(M.dayNumber(86400, 0), 1, "day 1")
eq(M.dayNumber(86400, -3600), 0, "an offset moves the day")
eq(M.dayString(0), "19700101", "dayString epoch")
eq(M.dayString(19723), "20240101", "dayString 2024-01-01")
eq(M.dayString(19782), "20240229", "dayString leap day")
eq(M.dayString(19783), "20240301", "dayString after the leap day")
eq(M.dayString(20000), "20241004", "dayString 20000")
eq(#cfg.milestones, 9, "nine milestones")
eq(M.maskAtLogin(1000, 0, cfg), 127, "a level 1000 character has seven milestones recorded silently")
eq(M.maskAtLogin(2000, 0, cfg), 511, "level 2000: nine bits")
do
	local crossed, mask = M.milestonesCrossed(499, 500, 31, cfg)
	check(#crossed == 1 and crossed[1] == 500 and mask == 63, "level 500 is a milestone")
	crossed, mask = M.milestonesCrossed(1400, 2010, 127, cfg)
	check(#crossed == 2 and crossed[1] == 1500 and crossed[2] == 2000 and mask == 511, "two milestones in one level-up")
end
eq(M.returnStart(100), 800, "returnStart")
do
	local due, new, cohort = M.returnCheck(0, 105, cfg)
	check(#due == 0 and new == 0 and cohort == nil, "no value: a character from before the install")
	due, new, cohort = M.returnCheck(-1, 105, cfg)
	check(#due == 0 and cohort == nil, "storage -1")
	due, new, cohort = M.returnCheck(800, 100, cfg)
	check(#due == 0 and new == 800 and cohort == 100, "same day: nothing")
	due, new = M.returnCheck(800, 101, cfg)
	check(#due == 1 and due[1] == "d1" and new == 801, "next day: d1")
	due, new = M.returnCheck(801, 101, cfg)
	check(#due == 0 and new == 801, "d1 counts once")
	due, new = M.returnCheck(801, 102, cfg)
	check(#due == 0, "day 2: nothing new")
	due, new = M.returnCheck(801, 103, cfg)
	check(#due == 1 and due[1] == "d3" and new == 803, "day 3: d3")
	due, new = M.returnCheck(800, 110, cfg)
	check(#due == 3 and new == 807, "a long absence: all three at once")
	due, new = M.returnCheck(807, 200, cfg)
	check(#due == 0 and new == 807, "all counted: nothing more")
end
-- O437 retention windows: pure logic
do
	eq(#cfg.retainWindows, 5, "five retention windows")
	local due, new = M.retainCheck(0, 0, 105, cfg)
	check(#due == 0 and new == 0, "no cohort day: a character from before the install")
	due, new = M.retainCheck(-1, 0, 105, cfg)
	check(#due == 0, "cohort -1")
	due, new = M.retainCheck(100, 0, 100, cfg)
	check(#due == 0 and new == 0, "same day: nothing")
	due, new = M.retainCheck(100, 0, 101, cfg)
	check(#due == 3 and due[1] == "d1" and due[2] == "in7" and due[3] == "in30" and new == 25, "day 1: d1 and both unions")
	due, new = M.retainCheck(100, 25, 101, cfg)
	check(#due == 0 and new == 25, "day 1 again: nothing twice")
	due, new = M.retainCheck(100, 25, 102, cfg)
	check(#due == 1 and due[1] == "d2_7" and new == 27, "day 2: only the days 2-7 window, the unions are counted")
	due, new = M.retainCheck(100, 27, 107, cfg)
	check(#due == 0 and new == 27, "day 7: days 2-7 already counted")
	due, new = M.retainCheck(100, 27, 108, cfg)
	check(#due == 1 and due[1] == "d8_30" and new == 31, "day 8: days 8-30")
	due, new = M.retainCheck(100, 31, 131, cfg)
	check(#due == 0 and new == 31, "day 31 is outside every window")
	due, new = M.retainCheck(100, 0, 105, cfg)
	check(#due == 3 and due[1] == "d2_7" and due[2] == "in7" and due[3] == "in30" and new == 26, "day 5, nothing before: no d1")
	due, new = M.retainCheck(100, 0, 120, cfg)
	check(#due == 2 and due[1] == "d8_30" and due[2] == "in30" and new == 20, "day 20: days 8-30 and in30, not in7")
	due, new = M.retainCheck(100, -1, 101, cfg)
	check(#due == 3 and new == 25, "flags -1 (unset) read as 0")
	due, new = M.retainCheck(100, 0, 99, cfg)
	check(#due == 0, "a clock that went back: nothing")
	check(math.type == nil or math.type(new) == "integer", "the flags are a whole number")
	local sql = M.retainSinceSql("chaos_progress_metrics", 20400, "retain_since")
	eq(sql, "INSERT IGNORE INTO `chaos_progress_metrics` (`kind`, `k1`, `k2`, `n`) VALUES ('meta', 'retain_since', '', 20400)", "retain_since statement")
	eq(M.retainSinceSql("t", 0, "retain_since"), nil, "day 0: no statement")
	eq(M.retainSinceSql("t", "20400; DROP TABLE x", "retain_since"), nil, "text: no statement")
	eq(M.retainSinceSql("t", 0 / 0, "retain_since"), nil, "NaN: no statement")
	eq(M.retainSinceSql("t", 1e30, "retain_since"), nil, "huge: no statement")
	eq(M.retainSinceSql("t", 20400.7, "retain_since"), "INSERT IGNORE INTO `t` (`kind`, `k1`, `k2`, `n`) VALUES ('meta', 'retain_since', '', 20400)", "a fraction is floored")
	check(M.retainSinceSql("t", 20400, "a'b; --"):find("'ab'", 1, true) ~= nil, "the key keeps letters, digits and _ only")
	local seen = {}
	for _, k in ipairs(M.KINDS) do seen[k] = true end
	check(seen.retain, "retain is a kind")
	for _, w in ipairs(cfg.retainWindows) do
		check(#w.key <= 16 and w.from >= 1 and w.to >= w.from and w.to <= 30, "window " .. w.key .. " is within days 1-30")
	end
end
do
	local b, m = M.firstUseMark(0, "dungeon", cfg)
	check(b == true and m == 1, "first dungeon sets bit 0")
	b, m = M.firstUseMark(m, "dungeon", cfg)
	check(b == false and m == 1, "a second dungeon does not count")
	b, m = M.firstUseMark(m, "craft", cfg)
	check(b == true and m == 1 + 2 ^ 11, "craft is bit 11")
	b, m = M.firstUseMark(1, "nonsense", cfg)
	check(b == false and m == 1, "an unknown system counts nothing")
	b, m = M.firstUseMark(-5, "rift", cfg)
	check(b == true and m == 2, "a negative mask reads as 0")
end
eq(M.playedBucket(61, cfg), "90", "played bucket")
eq(M.playedBucket(10 ^ 7, cfg), "inf", "played bucket, open")
do
	local rows = M.stopRows({{band = 1, pz = 7, cx = 12, cy = 12, gone = 3}, {band = 1, pz = 7, cx = 13, cy = 13, gone = 2},
		{band = 3, pz = 7, cx = 12, cy = 12, gone = 0}, {band = 20, pz = 9, cx = 1, cy = 1, gone = 6}},
		{{name = "Ember Caves", x = 100, y = 100, z = 7}}, cfg)
	eq(#rows, 2, "stopRows: two areas, a zero count dropped")
	check(rows[1].kind == "stop" and rows[1].k1 == "Ember Caves" and rows[1].k2 == "1-5" and rows[1].n == 5, "two cells of one area add up")
	check(rows[2].k1 == "Outside hunts, floor 9" and rows[2].k2 == "901+" and rows[2].n == 6, "far away: outside hunts, open band")
	local q = M.stopSql(cfg, 2000000, "1 = 1")
	check(q:find("GROUP BY `band`, `sid`, `pz`, `cx`, `cy`", 1, true) and q:find("`lastlogin` < " .. (2000000 - 14 * 86400), 1, true)
		and not q:find("`name`", 1, true), "stopSql: grouped, gone only, no name")
	local chunks = M.setSqlChunks((function() local r = {} for i = 1, 450 do r[i] = {kind = "stop", k1 = "a" .. i, k2 = "b", n = 1} end return r end)(),
		"t", db.escapeString)
	eq(#chunks, 3, "setSqlChunks: 200 rows per statement")
end


-- O258 last hunt: stable ids, the kill hook, the stop query and rows
do
	local a, b = M.stableId("ember-caves"), M.stableId("frost-hold")
	check(a >= 1 and a <= 1073741789 and a ~= b and a == M.stableId("ember-caves"), "stableId: stable, in range, differs")
	check(M.stableId("") == 5382, "stableId: fixed value")
	local sp = {{name = "Ember Caves", x = 100, y = 100, z = 7, sid = a}, {name = "Frost Hold", x = 150, y = 100, z = 7, sid = b}}
	local sess = {}
	eq(M.huntMark(sess, {x = 105, y = 100, z = 7}, 1000, sp, cfg), a, "huntMark: a kill in a hunt gives its id")
	eq(M.huntMark(sess, {x = 150, y = 100, z = 7}, 1030, sp, cfg), nil, "huntMark: throttled inside 60 s")
	eq(M.huntMark(sess, {x = 105, y = 100, z = 7}, 1061, sp, cfg), nil, "huntMark: same hunt, no write")
	eq(M.huntMark(sess, {x = 150, y = 100, z = 7}, 1122, sp, cfg), b, "huntMark: another hunt after 60 s")
	eq(M.huntMark(sess, {x = 900, y = 900, z = 7}, 1200, sp, cfg), nil, "huntMark: outside every hunt")
	eq(sess.hunt, b, "huntMark: the cache keeps the last hunt")
	local q = M.stopSql(cfg, 2000000, "1 = 1")
	check(q:find("LEFT JOIN `player_storage` AS `ps` ON `ps`.`player_id` = `players`.`id` AND `ps`.`key` = 7102833", 1, true),
		"stopSql: joins player_storage on the hunt key")
	check(q:find("IF(`ps`.`value` > 0, 0, FLOOR(`players`.`posx` / 8))", 1, true)
		and q:find("GROUP BY `band`, `sid`, `pz`, `cx`, `cy`", 1, true), "stopSql: cell fallback, one grouped query")
	local rows = M.stopRows({{band = 1, sid = a, pz = 0, cx = 0, cy = 0, gone = 4}, {band = 1, sid = a, gone = 2},
		{band = 1, sid = 12345, gone = 6}, {band = 1, sid = 0, pz = 7, cx = 12, cy = 12, gone = 3}}, sp, cfg)
	eq(#rows, 2, "stopRows: a hunt (with the fallback cell of it) and a removed hunt")
	local by = {}
	for _, r in ipairs(rows) do by[r.k1] = r.n end
	eq(by["Ember Caves"], 9, "stopRows: stored hunts add to the fallback cells of the same area")
	eq(by[cfg.removedArea], 6, "stopRows: an id no place has")
end
do
	TILESTATE_PROTECTIONZONE = 1
	local pz = false
	local function mkTile() return {hasFlag = function() return pz end} end
	local hunter = mk({id = 40, guid = 40, name = "Synthetic Hunter", player = true, level = 30, group = 1, lastLogin = 5,
		pos = {x = 101, y = 100, z = 7}})
	function hunter:getTile() return mkTile() end
	local mob = mk({id = 140, name = "Dragon"})
	ChaosMetrics.spots = {{name = "Ember Caves", x = 100, y = 100, z = 7, sid = M.stableId("ember")}}
	local sid = M.stableId("ember")
	registry.ChaosMetricsLogin.onLogin(hunter)
	check(hunter.events.ChaosMetricsKill, "the kill event is registered at login")
	local function kill(t) clock = clock + t registry.ChaosMetricsKill.onKill(hunter, mob) end
	pz = true
	kill(100)
	check(hunter.storage[cfg.huntStorage] == nil, "no hunt stored in a protection zone")
	pz = false
	kill(10)
	check(hunter.storage[cfg.huntStorage] == nil, "throttled: the check in the zone counted")
	kill(100)
	eq(hunter.storage[cfg.huntStorage], sid, "a kill in a hunt stores its id")
	local writes = 0
	local set = hunter.setStorageValue
	function hunter:setStorageValue(k, v) if k == cfg.huntStorage then writes = writes + 1 end return set(self, k, v) end
	kill(100)
	kill(100)
	eq(writes, 0, "the same hunt is not written again")
	hunter.pos = {x = 500, y = 500, z = 7}
	kill(100)
	eq(hunter.storage[cfg.huntStorage], sid, "a kill in town keeps the last hunt")
	registry.ChaosMetricsKill.onKill(hunter, hunter) -- a player target is not a monster kill
	hunter.pos = {x = 101, y = 100, z = 7}
	hunter.inArena = true
	kill(100)
	eq(writes, 0, "an instance is not a hunt")
	hunter.inArena = false
	-- a relog reads the stored hunt: no write for the same hunt
	registry.ChaosMetricsLogin.onLogin(hunter)
	kill(100)
	eq(writes, 0, "a new session starts from the stored hunt")
	registry.ChaosMetricsKill.onKill(bot, mob)
	check(bot.storage[cfg.huntStorage] == nil, "a tester is not marked")
	ChaosMetrics.spots = {{name = "Ember Caves", x = 100, y = 100, z = 7}}
end

-- the engine file
registry.ChaosMetricsStartup.onStartup()
ChaosMetrics.spots = {{name = "Ember Caves", x = 100, y = 100, z = 7}}
local firstDay = math.floor(newbie.storage[cfg.returnStorage] / 8)
flushAll()
eq(key("cohort", M.dayString(firstDay)), 1, "cohort: one new character on its first day")
eq(newbie.storage[cfg.returnStorage], firstDay * 8, "first login stores the day")
check(vet.storage[cfg.returnStorage] == nil, "an older character has no return value")
check(bot.storage[cfg.returnStorage] == nil and gm.storage[cfg.returnStorage] == nil, "tester and staff have none")

-- return: d1, d3, d7
local ret = mk({id = 20, guid = 20, name = "Synthetic Ret", player = true, level = 3, group = 1, lastLogin = 0, pos = {x = 1, y = 1, z = 7}})
local function relog(p, days)
	clock = clock + days * 86400
	p.lastLogin = 1
	registry.ChaosMetricsLogin.onLogin(p)
	flushAll()
end
local retDay = ChaosMetrics.today()
registry.ChaosMetricsLogin.onLogin(ret)
flushAll()
eq(key("cohort", M.dayString(retDay)), 1, "cohort of the day: the new character")
relog(ret, 0)
eq(key("return", "d1", M.dayString(retDay)), nil, "same day: no return")
relog(ret, 1)
eq(key("return", "d1", M.dayString(retDay)), 1, "next day: d1")
relog(ret, 0)
eq(key("return", "d1", M.dayString(retDay)), 1, "d1 counts once")
relog(ret, 2)
eq(key("return", "d3", M.dayString(retDay)), 1, "day 3: d3")
eq(key("return", "d7", M.dayString(retDay)), nil, "not yet d7")
relog(ret, 5)
eq(key("return", "d7", M.dayString(retDay)), 1, "day 8: d7")
eq(key("return", "d3", M.dayString(retDay)), 1, "d3 stays 1")

-- O437 retention through the engine file: cohort day, windows once each, tester and staff left out
do
	local day0 = ChaosMetrics.today()
	local d = M.dayString(day0)
	local r = mk({id = 30, guid = 30, name = "Synthetic Rt", player = true, level = 3, group = 1, lastLogin = 0, pos = {x = 1, y = 1, z = 7}})
	local late = mk({id = 31, guid = 31, name = "Synthetic Late", player = true, level = 3, group = 1, lastLogin = 0, pos = {x = 1, y = 1, z = 7}})
	local old = mk({id = 32, guid = 32, name = "Synthetic Old", player = true, level = 40, group = 1, lastLogin = 99, pos = {x = 1, y = 1, z = 7}})
	local rbot = mk({id = 33, guid = 33, name = "Tester Rt", player = true, level = 3, group = 1, lastLogin = 0, pos = {x = 1, y = 1, z = 7},
		storage = {[Chaos.storage.tester] = 1}})
	local rgm = mk({id = 34, guid = 34, name = "Staff Rt", player = true, level = 3, group = 3, lastLogin = 0, pos = {x = 1, y = 1, z = 7}})
	local all5 = {r, late, old, rbot, rgm}
	for _, p in ipairs(all5) do registry.ChaosMetricsLogin.onLogin(p) end
	flushAll()
	eq(key("cohort", d), 2, "cohort: the two counted new characters")
	check(r.storage[cfg.retainStorage] == nil, "first login: no retention flag")
	local function again(days, who)
		clock = clock + days * 86400
		for _, p in ipairs(who) do p.lastLogin = 1 registry.ChaosMetricsLogin.onLogin(p) end
		flushAll()
	end
	local function got(k, n) return key("retain", k, d) == n end
	again(0, {r})
	check(key("retain", "d1", d) == nil and r.storage[cfg.retainStorage] == nil, "same day: no retention")
	again(1, {r, old, rbot, rgm})
	check(got("d1", 1) and got("in7", 1) and got("in30", 1) and key("retain", "d2_7", d) == nil and key("retain", "d8_30", d) == nil,
		"day 1: d1 and the two unions")
	eq(r.storage[cfg.retainStorage], 25, "flags d1 + in7 + in30")
	again(0, {r})
	check(got("d1", 1) and got("in7", 1), "a second login on day 1 counts nothing")
	again(1, {r})
	check(got("d1", 1) and got("d2_7", 1) and got("in7", 1) and got("in30", 1), "day 2: days 2-7, the unions stay at 1")
	-- `late` (first login on day0) first comes back on day 9, 7 days after the last step: days 8-30 and in30 only
	again(7, {late, r})
	check(key("retain", "d8_30", d) == 2, "day 9: r and late both in days 8-30")
	check(key("retain", "in30", d) == 2 and key("retain", "in7", d) == 1 and key("retain", "d1", d) == 1, "late is in30 only")
	eq(late.storage[cfg.retainStorage], 20, "late: d8_30 + in30")
	again(30, {r, late})
	check(key("retain", "d8_30", d) == 2 and key("retain", "in30", d) == 2, "day 39: outside every window, nothing more")
	check(old.storage[cfg.retainStorage] == nil and rbot.storage[cfg.retainStorage] == nil and rgm.storage[cfg.retainStorage] == nil,
		"an older character, a tester and staff have no retention flag")
	for k, _ in pairs(tbl) do
		check(not (k:find("^retain|") and k:find("Synthetic", 1, true)), "no name in a retain key")
	end
end

-- first use of a system, through the wrapped APIs and the direct call
local f = mk({id = 21, guid = 21, name = "Synthetic Fu", player = true, level = 12, group = 1, lastLogin = 5, pos = {x = 1, y = 1, z = 7}})
onlineList = {f, bot, gm}
registry.ChaosMetricsLogin.onLogin(f)
registry.ChaosMetricsLogin.onLogin(bot)
registry.ChaosMetricsLogin.onLogin(gm)
local calls = {}
ChaosLeaderboard = {record = function(board, who, value, mode) calls[#calls + 1] = board return {} end}
ChaosSeasonJourney = {emit = function() return true end}
ChaosTower = {recordRun = function() end}
ChaosWaystoneAtlas = {beginRun = function() return {} end}
ChaosMarket = {list = function(player, d) return d == "ok" end, buy = function(player, d) return d == "ok" end}
ChaosCrafting = {apply = function(orbKey, item) return item ~= nil, {} end}
registry.ChaosMetricsStartup.onStartup() -- installs the hooks
ChaosMetrics.spots = {{name = "Ember Caves", x = 100, y = 100, z = 7}}
ChaosLeaderboard.record("rift", f, 3, "max")
ChaosLeaderboard.record("rift", f, 4, "max")
ChaosLeaderboard.record("arena1v1", f, 1500, "max") -- no system
ChaosLeaderboard.record("bounty", {guid = 21, name = "Synthetic Fu"}, 1, "add")
ChaosLeaderboard.record("defender", {guid = 99, name = "Nobody Online"}, 5, "add") -- offline: nothing
ChaosLeaderboard.record("worldboss", {guid = 21, name = "Synthetic Fu"}, 100, "add")
check(#calls == 6, "the wrapped function still runs: " .. #calls)
ChaosSeasonJourney.emit(f, "dungeon_clears", 1)
ChaosSeasonJourney.emit(f, "other_stat", 1)
ChaosTower.recordRun(f, 0, 30) -- no floor cleared
ChaosTower.recordRun(f, 3, 60)
ChaosWaystoneAtlas.beginRun(1, 2, {opener = 21})
ChaosWaystoneAtlas.beginRun(2, 2, {opener = 999})
check(ChaosMarket.list(f, "refused") == false, "market list returns as before")
ChaosMarket.list(f, "refused")
ChaosMarket.buy(f, "ok")
ChaosCrafting.apply("alchemy", nil)
local item = {getTopParent = function() return f end}
local okApply = ChaosCrafting.apply("alchemy", item)
check(okApply == true, "crafting returns as before")
eq(ChaosMetrics.firstUse(f, "pocketboss"), true, "direct call")
eq(ChaosMetrics.firstUse(f, "pocketboss"), false, "direct call, second time")
-- O374 last system: kept on every success, not only the first
eq(f.storage[cfg.lastSystemStorage], M.systemIndex("pocketboss", cfg), "last system: pocket boss")
ChaosMarket.buy(f, "ok")
eq(f.storage[cfg.lastSystemStorage], M.systemIndex("market", cfg), "last system: market again (not a first use)")
eq(M.systemIndex("dungeon", cfg), 1, "system index 1")
eq(M.systemIndex("nonsense", cfg), nil, "unknown system")
eq(cfg.lastSystemStorage, 7102834, "last system storage in the metrics block")
eq(ChaosMetrics.firstUse(bot, "dungeon"), false, "a tester bot is not counted")
eq(ChaosMetrics.firstUse(gm, "dungeon"), false, "staff is not counted")
f.party = {getMembers = function() return {} end}
f.guild = nil
ChaosMetrics.memberCheck()
f.party = {getMembers = function() return {{}} end}
ChaosMetrics.memberCheck()
f.guild = {}
ChaosMetrics.memberCheck()
ChaosMetrics.memberCheck()
flushAll()
for _, sys in ipairs({"rift", "bounty", "worldboss", "dungeon", "tower", "waystone", "market", "craft", "pocketboss", "party", "guild"}) do
	local found = 0
	for k, v in pairs(tbl) do
		if k:find("^first|" .. sys .. "|11%-15|") then found = found + v end
	end
	eq(found, 1, "first use of " .. sys .. " counted once")
end
local total = 0
for k, v in pairs(tbl) do if k:find("^first|") then total = total + v end end
eq(total, 11, "eleven first uses, no invasion (offline), no tester or staff")
-- played minutes: onlinetime 600 s = 10 minutes at the login, bucket 15 for the first use a few minutes later
check(key("first", "rift", "11-15|15") == 1 or key("first", "rift", "11-15|10") == 1, "first use: band and played-minutes bucket")
-- a guild at login is not a first use
local g = mk({id = 22, guid = 22, name = "Synthetic Gu", player = true, level = 12, group = 1, lastLogin = 5, pos = {x = 1, y = 1, z = 7}, guild = {}})
onlineList = {g}
registry.ChaosMetricsLogin.onLogin(g)
ChaosMetrics.memberCheck()
flushAll()
total = 0
for k, v in pairs(tbl) do if k:find("^first|guild|") then total = total + v end end
eq(total, 1, "already in a guild at login: not counted")
eq(g.storage[cfg.firstStorage], 2 ^ 8, "the guild bit is set silently")

-- a character whose onlinetime holds the clock (the stock engine before src-patch 0095): the milestone is marked, no
-- time bucket is guessed, a first use counts in the "?" bucket
do
	playersOnline.onlinetime[23] = 1795718727
	local c = mk({id = 23, guid = 23, name = "Synthetic Clock", player = true, level = 9, group = 1, lastLogin = 1795717836,
		pos = {x = 1, y = 1, z = 7}})
	onlineList = {c}
	registry.ChaosMetricsLogin.onLogin(c)
	eq(ChaosMetrics.sessions[23].base, false, "clock value: base unknown")
	clock = clock + 120
	c.level = 10
	advance(c, SKILL_LEVEL, 9, 10)
	eq(c.storage[cfg.storage], 1, "clock value: level 10 marked")
	eq(ChaosMetrics.firstUse(c, "rift"), true, "clock value: first use still counted")
	flushAll()
	local ttl10 = 0
	for k, v in pairs(tbl) do if k:find("^ttl|10|") then ttl10 = ttl10 + v end end
	eq(ttl10, 1, "clock value: no new time-to-level row (only the newbie's)")
	eq(key("first", "rift", "6-10|?"), 1, "clock value: first use in the ? bucket")
	for k in pairs(tbl) do check(not k:find("|inf$") or not k:find("^ttl|"), "no ttl row in inf: " .. k) end
	registry.ChaosMetricsLogout.onLogout(c)
end

-- where they stop: written with the churn snapshot, replaced each time
local stopArea = key("stop", "Ember Caves", "1-5")
eq(stopArea, 3, "stop: band 1 near the hunt")
eq(key("stop", "Ember Caves", "6-10"), 2, "stop: band 2 near the hunt")
eq(key("stop", "Outside hunts, floor 9", "1-5"), 4, "stop: outside hunts")
stopRowsMock = {{band = 2, pz = 7, cx = 12, cy = 12, gone = 7}}
clock = clock + cfg.churnEverySeconds
registry.ChaosMetricsThink.onThink(60000)
eq(key("stop", "Ember Caves", "6-10"), 7, "stop: the snapshot replaces")
eq(key("stop", "Ember Caves", "1-5"), nil, "stop: old rows are gone")
eq(key("stop", "Outside hunts, floor 9", "1-5"), nil, "stop: old rows are gone, outside")

-- O751 gold sinks: the core counters
do
	local s = M.newState()
	eq(M.sinkKey("gambler", cfg), "gambler", "a listed sink")
	eq(M.sinkKey("market_tax", cfg), "market_tax", "the market tax is listed")
	eq(M.sinkKey("nope", cfg), "other", "an unknown sink counts as other")
	eq(M.sinkKey(nil, cfg), "other", "no sink counts as other")
	for _, k in ipairs({"gambler", "market_tax", "market_fee", "blessing", "restock", "respec", "fusion", "salvage", "repair",
		"other"}) do
		eq(M.sinkKey(k, cfg), k, "sink " .. k .. " listed")
	end
	check(M.addGoldSink(s, "gambler", "31-40", 1500.7, false, cfg), "a payment")
	check(M.addGoldSink(s, "gambler", "31-40", 500, false, cfg), "a second payment")
	check(M.addGoldSink(s, "gambler", "31-40", 300, true, cfg), "gold given back")
	check(not M.addGoldSink(s, "gambler", "31-40", 0, false, cfg), "0 gold is no payment")
	check(not M.addGoldSink(s, "gambler", "31-40", -5, false, cfg), "negative gold is refused")
	check(not M.addGoldSink(s, "gambler", "31-40", 0 / 0, false, cfg), "NaN is refused")
	check(not M.addGoldSink(s, "gambler", "31-40", "lots", false, cfg), "text is refused")
	check(M.addGoldSink(s, "market_tax", nil, 3e12, false, cfg), "a huge payment is clipped, not dropped")
	local got = {}
	for _, r in ipairs(M.rows(s)) do got[r.kind .. "|" .. r.k1 .. "|" .. r.k2] = r.n end
	eq(got["sink_gold|gambler|31-40"], 2000, "gold summed, whole gold")
	eq(got["sink_n|gambler|31-40"], 2, "payments counted, a refund is not a payment")
	eq(got["sink_back|gambler|31-40"], 300, "gold given back on its own row")
	eq(got["sink_gold|market_tax|-"], cfg.goldSinkMax, "no band: '-', clipped at goldSinkMax")
	local n = 0
	for _ in pairs(got) do n = n + 1 end
	eq(n, 5, "nothing else counted")
	local q = M.flushSql(s, "chaos_progress_metrics", function(v) return "'" .. tostring(v) .. "'" end)[1]
	check(q:find("('sink_gold', 'gambler', '31-40', 2000)", 1, true) ~= nil, "the flush writes the sink row")
end

-- O751 gold sinks: Chaos.pay and Chaos.goldSink on the engine (carried coins, then the bank)
do
	local function wallet(p, carried, bank)
		p.money, p.bank = carried, bank
		function p:getMoney() return self.money end
		function p:removeMoney(n) if self.money < n then return false end self.money = self.money - n return true end
		function p:getBankBalance() return self.bank end
		function p:setBankBalance(v) self.bank = v return true end
		function p:sendTextMessage() end
		return p
	end
	local payer = wallet(mk({id = 30, guid = 30, name = "Synthetic Payer", player = true, level = 120, group = 1, lastLogin = 5,
		pos = {x = 1, y = 1, z = 7}}), 1000, 50000)
	local tester = wallet(mk({id = 31, guid = 31, name = "Tester Payer", player = true, level = 120, group = 1, lastLogin = 5,
		pos = {x = 1, y = 1, z = 7}, storage = {[Chaos.storage.tester] = 1}}), 1000, 50000)
	onlineList = {payer, tester}
	registry.ChaosMetricsLogin.onLogin(payer)
	registry.ChaosMetricsLogin.onLogin(tester)
	local ok, fromCoins, fromBank = Chaos.pay(payer, 3000, true, "gambler")
	check(ok == true and fromCoins == 1000 and fromBank == 2000, "Chaos.pay keeps its results")
	check(Chaos.pay(payer, 400, true), "a payment with no sink")
	check(Chaos.pay(payer, 200, true, "made_up"), "a payment with an unknown sink")
	check(not Chaos.pay(payer, 10 ^ 9, true, "gambler"), "a payment that cannot be paid")
	check(Chaos.pay(payer, 0, true, "gambler"), "a payment of 0")
	check(Chaos.goldSink(payer, "gambler", 1000, true), "a refund counted")
	check(Chaos.pay(tester, 500, true, "gambler"), "a tester bot pays")
	check(not Chaos.goldSink(tester, "gambler", 500), "a tester bot is never counted")
	check(Chaos.goldSink(nil, "market_tax", 77), "a market fill with the seller offline counts in band '-'")
	-- the systems name their sink
	local function src(path)
		local f = assert(io.open(path, "r"))
		local t = f:read("*a")
		f:close()
		return t
	end
	check(src("data/scripts/chaos/gamble.lua"):find('Chaos.pay(player, amount, nil, "gambler")', 1, true) ~= nil, "the Gambler names its sink")
	check(src("data/scripts/chaos/gamble.lua"):find('Chaos.goldSink(player, "gambler", amount, true)', 1, true) ~= nil, "a Gambler refund")
	check(src("data/scripts/chaos/gentledeath.lua"):find('"blessing")', 1, true) ~= nil, "blessings name their sink")
	check(src("data/scripts/chaos/respec.lua"):find('"respec")', 1, true) ~= nil, "respec names its sink")
	check(src("data/scripts/chaos/restock.lua"):find('"restock")', 1, true) ~= nil, "restock names its sink")
	local mk_ = src("data/scripts/chaos/market.lua")
	local _, fees = mk_:gsub('Chaos.goldSink%(player, "market_fee"', "")
	local _, taxes = mk_:gsub('"market_tax", f?tax%)', "")
	eq(fees, 2, "the market's two listing fees (an offer, a buy order)")
	eq(taxes, 2, "the market's two gold taxes (a purchase, a buy order fill)")
	flushAll()
	eq(key("sink_gold", "gambler", "101-150"), 3000, "Gambler gold in the payer's band")
	eq(key("sink_n", "gambler", "101-150"), 1, "one Gambler payment")
	eq(key("sink_back", "gambler", "101-150"), 1000, "the Gambler refund")
	eq(key("sink_gold", "other", "101-150"), 600, "no sink and an unknown one count as other")
	eq(key("sink_n", "other", "101-150"), 2, "two other payments")
	eq(key("sink_gold", "market_tax", "-"), 77, "the offline fill tax")
	eq(payer.money + payer.bank, 1000 + 50000 - 3600, "the payer paid 3,600 gold")
	Chaos.metricsConfig.enabled = false
	check(not Chaos.goldSink(payer, "gambler", 10), "disabled: no gold sink counted")
	Chaos.metricsConfig.enabled = true
	onlineList = {}
end

-- the first session of a new character ends with a logout, a death (the engine runs no onLogout there and the relog is
-- no first login any more) or the shutdown (its event comes before the characters are kicked): counted once each time
do
	local function fresh(id)
		return mk({id = id, guid = id + 600, name = "Synthetic " .. id, player = true, level = 1, group = 1, lastLogin = 0,
			pos = {x = 105, y = 100, z = 7}})
	end
	local function sum()
		local n = 0
		for k, v in pairs(tbl) do if k:find("^session1") then n = n + v end end
		return n
	end
	flushAll()
	local base10, base20, base = key("session1", "10") or 0, key("session1", "20") or 0, sum()
	local out, dead = fresh(41), fresh(42)
	registry.ChaosMetricsLogin.onLogin(out)
	registry.ChaosMetricsLogin.onLogin(dead)
	clock = clock + 480
	logout(out)
	clock = clock + 600
	death(dead, nil, dragon, nil)
	-- the relog: a new creature id, a last login in the database
	local again = mk({id = 43, guid = 642, name = "Synthetic 42", player = true, level = 1, group = 1, lastLogin = clock,
		pos = {x = 105, y = 100, z = 7}})
	registry.ChaosMetricsLogin.onLogin(again)
	clock = clock + 7200
	logout(again)
	flushAll()
	eq((key("session1", "10") or 0) - base10, 1, "a logout after 8 minutes")
	eq((key("session1", "20") or 0) - base20, 1, "a death after 18 minutes")
	eq(sum() - base, 2, "the relog after the death is no second first session")
	local last = fresh(44)
	registry.ChaosMetricsLogin.onLogin(last)
	clock = clock + 480
	registry.ChaosMetricsShutdown.onShutdown()
	eq((key("session1", "10") or 0) - base10, 2, "the shutdown writes the open first sessions")
	logout(last)
	registry.ChaosMetricsShutdown.onShutdown()
	eq(sum() - base, 3, "the kick after it does not count again")
end

-- privacy: no player name, id or IP in any statement
local all = table.concat(queries, "\n")
for _, bad in ipairs({"Synthetic", "Tester Abc", "Staff Morgan", "lastip", "account_id", "`name`"}) do
	check(not all:find(bad, 1, true), "no '" .. bad .. "' in any statement")
end

-- disabled
Chaos.metricsConfig.enabled = false
local off = mk({id = 9, guid = 99, name = "Synthetic Off", player = true, level = 5, group = 1, lastLogin = 0, pos = {x = 1, y = 1, z = 7}})
registry.ChaosMetricsLogin.onLogin(off)
death(off, nil, dragon, nil)
check(next(ChaosMetrics.state.counts) == nil, "disabled: nothing counted")
Chaos.metricsConfig.enabled = true

-- clean never cuts a UTF-8 character in half
do
	eq(M.clean("abcdef", 4), "abcd", "ascii cut")
	eq(M.clean("ab\195\163cd", 3), "ab", "a 2-byte char at the cut is dropped whole")
	eq(M.clean("ab\195\163cd", 4), "ab\195\163", "a whole 2-byte char kept")
	eq(M.clean("a\226\130\172b", 3), "a", "a 3-byte char cut is dropped")
	eq(M.clean("a\226\130\172b", 4), "a\226\130\172", "a whole 3-byte char kept")
end
if failures == 0 then
	print(string.format("metrics_test: %d checks passed", count))
else
	print(string.format("metrics_test: %d of %d checks FAILED", failures, count))
	os.exit(1)
end
