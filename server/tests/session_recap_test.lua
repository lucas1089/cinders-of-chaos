-- Run from the server/ folder: luajit tests/session_recap_test.lua (and lua5.3; CI runs both)
-- Session recap on reconnect (O889; session_recap_core.lua, session_recap.lua, session_recap_config.lua, the table of
-- server/sql/chaos_session_recap.sql): the summary of a hunt session (top monster, best drop), which sessions are kept,
-- the SQL (quoting, columns equal to the .sql file), the message (away time, notes, a quick relog), the hello on / off and
-- the engine glue (stored at logout, sent once at the hello, market notes joined, the option off sends nothing).
local failures, checks = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		io.write("FAIL " .. label .. "\n")
	end
end
local function eq(a, b, label)
	check(a == b, tostring(label) .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

dofile("data/scripts/chaos/session_recap_core.lua")
local K = ChaosSessionRecapCore
local cfg = dofile("data/scripts/chaos/session_recap_config.lua")
eq(#K.validate(cfg), 0, "the shipped config is valid")
check(#K.validate({table = "players", minSeconds = -1}) >= 2, "a bad config")

dofile("data/scripts/chaos/hunt_core.lua")
local H = ChaosHunt
local s = {exp = 125000, lootValue = 48000, supplyValue = 9000, killCount = 212, kills = {["Cave Rat"] = 150, Troll = 62, Bat = 150},
	loot = {a = {name = "Orb of Awakening", o = true, value = 0}, b = {name = "Ember Blade", r = 4, value = 900},
		c = {name = "Gold Coin", value = 300}, d = {name = "Crown of Ash", u = true, r = 6, value = 10}}}
local sum = K.summary(s, 3600, H.isSpecial)
eq(sum.s, 3600, "seconds"); eq(sum.xp, 125000, "experience"); eq(sum.loot, 48000, "loot value"); eq(sum.profit, 39000, "profit")
eq(sum.kills, 212, "kills"); eq(sum.top[1], "Bat", "top monster: a tie goes to the name first"); eq(sum.top[2], 150, "top count")
eq(sum.drop, "Crown of Ash", "best drop: a unique first")
eq(K.summary(nil, 5), nil, "no session")
check(K.worth(cfg, sum), "an hour of hunting is kept")
check(not K.worth(cfg, K.summary({exp = 50, lootValue = 0, supplyValue = 0, killCount = 1, kills = {}, loot = {}}, 30)), "too short")
check(not K.worth(cfg, K.summary({exp = 0, lootValue = 0, supplyValue = 0, killCount = 0, kills = {}, loot = {}}, 900)), "nothing happened")

-- SQL
local ins = K.saveSql("chaos_session_recap", 42, {s = 10, xp = 5, loot = 6, profit = -3, kills = 2, top = {"O'Brien\\", 2}, drop = "x"}, 1000)
check(ins:find("REPLACE INTO `chaos_session_recap`", 1, true) ~= nil, "replace")
check(ins:find("'O\\'Brien\\\\'", 1, true) ~= nil, "quote and backslash escaped")
check(ins:find("(42, 1000, 10, 5, 6, -3, 2,", 1, true) ~= nil, "numbers in order, a loss kept")
check(K.loadSql("chaos_session_recap", 42):find("`shown` = 0", 1, true) ~= nil, "only an unshown row")
check(K.shownSql("chaos_session_recap", 42):find("SET `shown` = 1 WHERE `player_id` = 42", 1, true) ~= nil, "mark shown")
do
	local f = assert(io.open("sql/chaos_session_recap.sql", "r"))
	local sqlText = f:read("*a")
	f:close()
	local create = K.createSql("chaos_session_recap")
	for col in create:gmatch("`([%w_]+)` [a-z]+%(") do
		check(sqlText:find("`" .. col .. "`", 1, true) ~= nil, "column " .. col .. " in the .sql file")
	end
	check(sqlText:find("CREATE TABLE IF NOT EXISTS `chaos_session_recap`", 1, true) ~= nil, "the .sql file creates the table")
end

-- rows and messages
local now = 2000000000
local row = {ended_at = now - 7200, seconds = 3600, xp = 125000, loot = 48000, profit = 39000, kills = 212, top_name = "Bat", top_count = 150, drop_name = ""}
local back = K.fromRow(cfg, row, now)
eq(back.top[1], "Bat", "row top"); eq(back.drop, nil, "no drop"); eq(back.at, now - 7200, "ended at")
eq(K.fromRow(cfg, {ended_at = now - 30 * 86400}, now), nil, "too old"); eq(K.fromRow(cfg, nil, now), nil, "no row")
local msg = K.message(cfg, back, {"3 items sold for 4.2M gold"}, now, now - 7200)
eq(msg.away, 7200, "away two hours"); eq(msg.xp, 125000, "xp in the message"); eq(msg.notes[1], "3 items sold for 4.2M gold", "a note")
eq(K.message(cfg, back, {}, now, now - 10), nil, "a quick relog with no note: nothing")
eq(#K.message(cfg, back, {"sold"}, now, now - 10).notes, 1, "a quick relog with a note: shown")
eq(K.message(cfg, nil, {}, now, now - 7200), nil, "nothing at all: nothing")
eq(K.message(cfg, nil, {"a", "b", "c", "d", "e", "f"}, now, 0).xp, nil, "notes only")
eq(#K.message(cfg, nil, {"a", "b", "c", "d", "e", "f"}, now, 0).notes, cfg.maxNotes, "notes capped")
eq(K.helloOn({on = 0}), false, "off"); eq(K.helloOn({on = 1}), true, "on"); eq(K.helloOn(nil), true, "old hello")

-- ---------------------------------------------------------------- engine glue
local registry, sent, queries = {}, {}, {}
local clock = now
local realTime = os.time
os.time = function() return clock end
CreatureEvent = function(name)
	local e = {name = name}
	function e:type() end
	function e:register() registry[name] = self end
	return e
end
GlobalEvent = CreatureEvent
local stored = {}
db = {
	query = function(q) queries[#queries + 1] = q return true end,
	asyncQuery = function(q)
		queries[#queries + 1] = q
		local guid = q:match("^REPLACE INTO .- VALUES %((%d+),")
		if guid then
			local v = {q:match("VALUES %((%d+), (%d+), (%d+), (%-?%d+), (%-?%d+), (%-?%d+), (%d+), '([^']*)', (%d+), '([^']*)', 0%)")}
			stored[tonumber(guid)] = {ended_at = tonumber(v[2]), seconds = tonumber(v[3]), xp = tonumber(v[4]), loot = tonumber(v[5]),
				profit = tonumber(v[6]), kills = tonumber(v[7]), top_name = v[8], top_count = tonumber(v[9]), drop_name = v[10], shown = 0}
		end
		local sg = q:match("SET `shown` = 1 WHERE `player_id` = (%d+)")
		if sg and stored[tonumber(sg)] then
			stored[tonumber(sg)].shown = 1
		end
		return true
	end
}
ChaosOpcodes = {sessionRecap = 177}
Chaos = {
	tables = {sessionRecap = "chaos_session_recap"},
	send = function(p, op, action, data) sent[#sent + 1] = {op = op, action = action, data = data} end,
	decode = function(b) return {action = "hello", data = {on = b == "on" and 1 or 0}} end,
	select = function(q, cols)
		local guid = tonumber(q:match("`player_id` = (%d+)"))
		local r = stored[guid]
		if r and r.shown == 0 then
			return {r}
		end
		return {}
	end
}
H.sessions = {[7] = s}
s.acc, s.since = 3600, nil
dofile("data/scripts/chaos/session_recap.lua")
local X = ChaosSessionRecap
local function player(id, guid, last)
	local p = {id = id, guid = guid, last = last, events = {}}
	function p:getId() return self.id end
	function p:getGuid() return self.guid end
	function p:getLastLogout() return self.last end
	function p:registerEvent(n) self.events[n] = true end
	return p
end
registry.ChaosSessionRecapStartup.onStartup()
check(queries[1]:find("CREATE TABLE IF NOT EXISTS", 1, true) ~= nil, "the table is made at startup")
local pl = player(1, 7, now - 100)
registry.ChaosSessionRecapLogin.onLogin(pl)
registry.ChaosSessionRecapLogout.onLogout(pl)
check(stored[7] ~= nil, "the session is stored at logout"); eq(stored[7].xp, 125000, "stored experience")
eq(stored[7].drop_name, "Crown of Ash", "stored drop")
-- back three hours later; the market delivery noted a sale before the hello
clock = now + 3 * 3600
local again = player(2, 7, now)
registry.ChaosSessionRecapLogin.onLogin(again)
X.note(again, "Ember Blade sold for 12,000 gold")
registry.ChaosSessionRecapExtended.onExtendedOpcode(again, 177, "on")
eq(#sent, 1, "one recap"); eq(sent[1].action, "recap", "recap"); eq(sent[1].op, 177, "on 177")
eq(sent[1].data.away, 3 * 3600, "away time"); eq(sent[1].data.kills, 212, "kills"); eq(sent[1].data.notes[1], "Ember Blade sold for 12,000 gold", "the sale")
eq(stored[7].shown, 1, "marked shown")
registry.ChaosSessionRecapExtended.onExtendedOpcode(again, 177, "on")
eq(#sent, 1, "a second hello: nothing (shown once)")
-- the option off: nothing sent, the row stays for later
stored[7].shown = 0
local off = player(3, 7, now)
registry.ChaosSessionRecapLogin.onLogin(off)
registry.ChaosSessionRecapExtended.onExtendedOpcode(off, 177, "off")
eq(#sent, 1, "off: nothing"); eq(stored[7].shown, 0, "off: the row stays unshown")
-- a short visit is not stored over the last real session
H.sessions[8] = {acc = 20, exp = 10, lootValue = 0, supplyValue = 0, killCount = 1, kills = {}, loot = {}}
local short = player(4, 8, now)
registry.ChaosSessionRecapLogout.onLogout(short)
eq(stored[8], nil, "too short: not stored")

os.time = realTime
print(string.format("session_recap_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
