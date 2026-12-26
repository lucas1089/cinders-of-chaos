-- Run from the server/ folder: luajit tests/realmwar_engine_test.lua (or lua5.3; CI runs both)
-- Realm War engine side (O864, realmwar.lua) on a mocked engine: everything off while realmwar_config.lua enabled = false
-- (no table, no answer, no hook points, no buff); then switched on in the test: the window (open, chooseSide,
-- support, board, claim), the account-wide side, the source hook (rift / waystone / invasion), Frontier kills in a zone
-- box with contract progress, the multi-client rule, the realm boss of the losing side (spawn, hold, death, respawn),
-- the Frontier Field (side against side only), the week settle (chests, owners, queued side change paid in tokens),
-- the XP and loot buff of last week's winners and the staff command.
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
dofile("data/scripts/chaos/chaos_constants.lua")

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

-- ---------------------------------------------------------------- the mocked engine
local registry, globals, talks, callbacks = {}, {}, {}, {}
function CreatureEvent(name)
	local o = {}
	function o:type() end
	function o:register() registry[name] = o end
	return o
end
function GlobalEvent(name)
	local o = {}
	function o:register() globals[name] = o end
	function o:interval() end
	return o
end
function TalkAction(words)
	local o = {}
	function o:separator() end
	function o:register() talks[words] = o end
	return o
end
EventCallback = setmetatable({}, {__index = function(t, k)
	if k == "register" then
		return function(self, prio) end
	end
end, __newindex = function(_, k, v) callbacks[k] = v end})
local queue = {}
function addEvent(fn, delay, ...) queue[#queue + 1] = {fn = fn, args = {...}} return #queue end
local queries = {}
local responses = {} -- {pattern, rows | function(query) -> rows}
db = {query = function(qq) queries[#queries + 1] = qq return true end, escapeString = function(s) return "'" .. tostring(s) .. "'" end,
	storeQuery = function() return false end}
Chaos.select = function(query)
	for i = #responses, 1, -1 do
		local r = responses[i]
		if query:find(r[1], 1, true) then
			if type(r[2]) == "function" then
				return r[2](query)
			end
			return r[2]
		end
	end
	return {}
end
local sent = {}
json = {encode = function(t) sent[#sent + 1] = t return "{}" end, decode = function(s) return s end}
Chaos.decode = function(buffer) return buffer end
local clock = ChaosTimezone.time({year = 2026, month = 12, day = 9, hour = 12, min = 0, sec = 0}) -- Wednesday
local realTime = os.time
os.time = function(tt) if tt then return realTime(tt) end return clock end

local creatures, nextId, players = {}, 1000, {}
Position = function(x, y, z) return {x = x, y = y, z = z} end
local function mkPlayer(name, guid, account, level, pos)
	local p = {name = name, guid = guid, account = account, level = level, pos = pos or Position(10, 10, 7), msgs = {},
		storage = {}, bank = 0, items = {}, events = {}}
	nextId = nextId + 1
	p.id = nextId
	function p:getId() return self.id end
	function p:getGuid() return self.guid end
	function p:getName() return self.name end
	function p:getLevel() return self.level end
	function p:getAccountId() return self.account end
	function p:isPlayer() return true end
	function p:isMonster() return false end
	function p:getMaster() return nil end
	function p:getPosition() return self.pos end
	function p:getStorageValue(k) return self.storage[k] or -1 end
	function p:setStorageValue(k, v) self.storage[k] = v end
	function p:sendTextMessage(_, text) self.msgs[#self.msgs + 1] = text end
	function p:sendExtendedOpcode() return true end
	function p:registerEvent(e) self.events[e] = true end
	function p:getBankBalance() return self.bank end
	function p:setBankBalance(v) self.bank = v end
	function p:getInbox() return nil end
	function p:getGroup() return {getId = function() return self.group or 1 end} end
	creatures[p.id] = p
	players[#players + 1] = p
	return p
end
Player = function(x)
	if type(x) == "table" then return x end
	for _, p in ipairs(players) do
		if p.id == x or p.name == x then return p end
	end
	return nil
end
local function mkMonster(name, pos, tier)
	nextId = nextId + 1
	local m = {id = nextId, name = name, pos = pos, tier = tier, events = {}, damage = {}}
	function m:getId() return self.id end
	function m:getName() return self.name end
	function m:getPosition() return self.pos end
	function m:isPlayer() return false end
	function m:isMonster() return true end
	function m:getMaster() return nil end
	function m:registerEvent(e) self.events[e] = true end
	function m:getDamageMap() return self.damage end
	function m:remove() creatures[self.id] = nil self.removed = true end
	creatures[m.id] = m
	return m
end
Creature = function(id) return creatures[id] end
local spawned = {}
Game = {
	getPlayers = function() return players end,
	createMonster = function(name, pos) local m = mkMonster(name, pos) spawned[#spawned + 1] = m return m end
}
Town = function() return nil end
ItemType = function(id) return {getName = function() return "orb " .. id end} end
Chaos.giveItem = function(p, id, cnt) p.items[id] = (p.items[id] or 0) + cnt return cnt end
local mc = {}
Chaos.isMultiClient = function(p) return mc[p.guid] == true end
local granted = {}
ChaosConquest = {balance = function() return 500 end, grantGuid = function(guid, amt) granted[#granted + 1] = {guid, amt} return amt end}
ChaosLootConfig = {rateMult = function() return 1 end}
ChaosTierOf = function(c) return c.tier or "normal" end
-- the season pass and the exclusives (O864 phases 5-6): record what the war sends them
local passCalls = {}
ChaosSeasonPass = {progress = function(p, stat, n) passCalls[#passCalls + 1] = {p = p, stat = stat, n = n} end}
local function passCount(stat)
	local c = 0
	for _, e in ipairs(passCalls) do if e.stat == stat then c = c + 1 end end
	return c
end
local grants, owned = {}, {}
ChaosExclusives = {grant = function(acc, key, source) if owned[acc .. key] then return false end
	owned[acc .. key] = true grants[#grants + 1] = {acc = acc, key = key, source = source} return true end,
	owns = function(acc, key) return owned[acc .. key] == true end}
local titleSources = {}
ChaosTitles = {register = function(name, fn) titleSources[name] = fn end}
Chaos.t = Chaos.t or function(_, text, ...) return string.format(text, ...) end

local function lastSent(action)
	for i = #sent, 1, -1 do
		if sent[i].action == action then return sent[i].data end
	end
	return nil
end
local function op(p, action, data)
	registry.ChaosRealmWarExtended.onExtendedOpcode(p, 158, {action = action, data = data or {}})
end
local function queryHas(text)
	for _, qq in ipairs(queries) do
		if qq:find(text, 1, true) then return true end
	end
	return false
end

-- ---------------------------------------------------------------- off (as shipped)
dofile("data/scripts/chaos/realmwar.lua")
local W = ChaosRealmWar
local cfg = W.cfg
eq(cfg.enabled, false, "ships off")
check(registry.ChaosRealmWarExtended and registry.ChaosRealmWarLogin and registry.ChaosRealmWarDeath, "events registered")
local hero = mkPlayer("Hero", 1001, 7, 1600)
globals.ChaosRealmWarStartup.onStartup()
registry.ChaosRealmWarLogin.onLogin(hero)
check(not hero.events.ChaosRealmWarExtended, "off: no events on the player")
op(hero, "open")
eq(#sent, 0, "off: the opcode answers nothing")
eq(W.onSource(hero, "rift", 15), 0, "off: no source points")
eq(W.onFieldMatch({{hero}, {hero}}, 1), 0, "off: no field")
globals.ChaosRealmWarThink.onThink(60000)
eq(#queries, 0, "off: no query at all")
globals.ChaosRealmWarZones.onThink(2000)
for _, e in ipairs(queue) do e.fn((table.unpack or unpack)(e.args)) end
eq(#sent, 0, "off: the zone watch and the login push send nothing")
eq(callbacks.onGainExperience(hero, mkMonster("x", Position(1, 1, 7)), 100, 100), 100, "off: no xp buff")
do
	local side, why = W.fieldSide(hero)
	eq(side, nil, "off: no Field side")
	eq(why, "off", "off: the Field says off")
	eq(W.titlesOf(hero), nil, "off: no season title")
	eq(W.syncSeason(hero), 0, "off: no season wings")
	eq(W.registerTitles(), false, "off: no title source")
	eq(titleSources.realmwar, nil, "off: nothing registered")
	eq(#passCalls, 0, "off: nothing sent to the season pass")
	eq(#grants, 0, "off: nothing granted")
end
eq(#queries, 0, "off: still no query")
check(talks["/realmwar"], "staff command")
hero.group = 5
talks["/realmwar"].onSay(hero, "/realmwar", "")
check(hero.msgs[#hero.msgs]:find("off", 1, true) ~= nil, "staff told it is off")

-- ---------------------------------------------------------------- on
cfg.enabled = true
cfg.zones[2].box = {100, 100, 140, 140, 7, 7}
cfg.zones[5].box = {200, 200, 240, 240, 7, 7}
W.frontierPath = os.tmpname()
globals.ChaosRealmWarStartup.onStartup()
check(queryHas("CREATE TABLE IF NOT EXISTS `chaos_realmwar_side`"), "tables created when on")
check(type(titleSources.realmwar) == "function", "on: the season titles registered at startup")
check(ChaosWrapChain.has(ChaosLootConfig.rateMult, "realmwar"), "loot wrapped")
registry.ChaosRealmWarLogin.onLogin(hero)
check(hero.events.ChaosRealmWarExtended, "events on the player")
-- the login push: state and bars a second later
do
	local n0 = #sent
	local e = queue[#queue]
	e.fn((table.unpack or unpack)(e.args))
	check(#sent >= n0 + 2 and lastSent("state") ~= nil, "login: state pushed")
	local b0 = lastSent("bars")
	check(b0 and #b0.zones == 9 and b0.here == 0, "login: bars with here = 0 outside the Frontier")
	-- the zone watch: entering zone 2 sends bars with here = 2, staying sends nothing, leaving sends here = 0
	sent = {}
	globals.ChaosRealmWarZones.onThink(2000)
	eq(#sent, 0, "zone watch: nothing while the player stays outside")
	hero.pos = Position(120, 120, 7)
	globals.ChaosRealmWarZones.onThink(2000)
	local b1 = lastSent("bars")
	check(b1 and b1.here == 2 and #b1.zones == 9, "zone watch: entering zone 2 sends bars with here = 2")
	sent = {}
	globals.ChaosRealmWarZones.onThink(2000)
	eq(#sent, 0, "zone watch: nothing while the player stays in the zone")
	W.pushBars()
	check(lastSent("bars") and lastSent("bars").here == 2, "the 5 minute push carries here")
	hero.pos = Position(10, 10, 7)
	sent = {}
	globals.ChaosRealmWarZones.onThink(2000)
	check(lastSent("bars") and lastSent("bars").here == 0, "zone watch: leaving sends here = 0")
	sent = {}
end
op(hero, "open")
local st = lastSent("state")
check(st ~= nil, "state sent")
eq(st.side, "", "no side yet")
check(st.canJoin, "can join at 1600")
eq(#st.zones, 9, "zones in the state")
eq(#st.contracts, 0, "no contracts without a side")
eq(W.onSource(hero, "rift", 15), 0, "no side: no points")
op(hero, "chooseSide", {side = "sky"})
eq(lastSent("msg").ok, true, "side chosen")
check(queryHas("INSERT INTO `chaos_realmwar_side`"), "side saved")
eq(lastSent("state").side, "sky", "state side")
eq(#lastSent("state").contracts, 3, "contracts with a side")
-- account-wide: the alt of the same account is on the same side
local alt = mkPlayer("Alt", 1002, 7, 1550)
eq(W.stateOf(alt).rec.side, "sky", "account-wide side")
op(alt, "chooseSide", {side = "hell"})
check(lastSent("msg").ok == false, "the alt cannot pick the other side for free")
local young = mkPlayer("Young", 1003, 8, 1200)
op(young, "chooseSide", {side = "hell"})
check(lastSent("msg").text:find("1500", 1, true) ~= nil, "the level is named")
-- support and source points
op(hero, "support", {zone = 3})
eq(W.players[1001].support, 3, "support set")
eq(hero.storage[cfg.storage + 1], 3, "support storage")
op(hero, "support", {zone = 99})
eq(W.players[1001].support, 3, "bad zone ignored")
local got = W.onSource(hero, "rift", 15)
eq(got, cfg.points.rift.hi, "rift tier 15 points")
eq(W.players[1001].e.zones[3], got, "to the supported zone")
eq(W.onSource(hero, "waystone", 12), 0, "waystone under XVI counts nothing")
check(W.onSource(hero, "waystone", 20) > 0, "waystone XX counts")
eq(W.onSource(hero, "invasion", 0.5), 30, "invasion by share")
eq(W.onSource(young, "rift", 15), 0, "below the level nothing")
-- Frontier kills
local before = W.players[1001].e.points
local mob = mkMonster("Ashwraith", Position(110, 110, 7), "normal")
registry.ChaosRealmWarDeath.onDeath(mob, nil, hero, hero)
eq(W.players[1001].e.points, before + 1, "a normal kill 1 point")
eq(W.players[1001].e.zones[2], 1, "zone 2 points")
local elite = mkMonster("Ashwraith", Position(110, 110, 7), "rare")
registry.ChaosRealmWarDeath.onDeath(elite, nil, hero, hero)
eq(W.players[1001].e.zones[2], 6, "elite 5")
local outside = mkMonster("Rat", Position(10, 10, 7), "normal")
registry.ChaosRealmWarDeath.onDeath(outside, nil, hero, hero)
eq(W.players[1001].e.zones[2], 6, "outside the Frontier nothing")
mc[1001] = true
registry.ChaosRealmWarDeath.onDeath(mkMonster("Ashwraith", Position(110, 110, 7)), nil, hero, hero)
eq(W.players[1001].e.zones[2], 6, "multi-client: no kill points")
mc[1001] = nil
-- the spawn callback registers only Frontier monsters
local sm = mkMonster("Ghoul", Position(120, 120, 7))
callbacks.onSpawn(sm, sm.pos)
check(sm.events.ChaosRealmWarDeath, "Frontier spawn registered")
local sm2 = mkMonster("Ghoul", Position(5, 5, 7))
callbacks.onSpawn(sm2, sm2.pos)
check(not sm2.events.ChaosRealmWarDeath, "other spawn not")
-- a contract done by kills
do
	local P = W.players[1001]
	local kc
	for _, c in ipairs(P.contracts) do
		if c.kind == "kill" then kc = c end
	end
	if not kc then
		P.contracts[1] = {slot = 1, kind = "kill", zone = 2, need = 3, points = 120}
		P.e.prog[1], P.e.done[1] = 0, false
		kc = P.contracts[1]
	end
	cfg.zones[kc.zone].box = cfg.zones[kc.zone].box or {300, 300, 310, 310, 7, 7}
	local b = cfg.zones[kc.zone].box
	local pts0 = P.e.points
	for _ = 1, kc.need do
		registry.ChaosRealmWarDeath.onDeath(mkMonster("Ghoul", Position(b[1], b[2], b[5])), nil, hero, hero)
	end
	check(P.e.done[kc.slot], "kill contract done")
	check(P.e.points >= pts0 + kc.need + 120, "contract points added")
	check(hero.msgs[#hero.msgs]:find("contract", 1, true) ~= nil, "contract message")
end
-- flush and totals
globals.ChaosRealmWarThink.onThink(60000)
check(queryHas("INSERT INTO `chaos_realmwar_points`"), "points flushed")
check(queryHas("INSERT INTO `chaos_realmwar_zones`"), "zones saved")

-- ---------------------------------------------------------------- realm boss
do
	responses[#responses + 1] = {"SUM(`points`)", {{side = "sky", p = 5000, n = 2}, {side = "hell", p = 1000, n = 2}}}
	local z = W.zones[5]
	z.zp = {sky = 4000, hell = 0}
	W.tick(60)
	check(z.bar > 0, "sky leads zone 5 (" .. z.bar .. ")")
	eq(z.boss.side, "hell", "the losing side's boss")
	eq(spawned[#spawned].name, "Lord of the Pit", "Lord of the Pit spawned")
	check(z.boss.alive, "alive")
	local boss = spawned[#spawned]
	check(lastSent("toast") and lastSent("toast").kind == "boss", "boss toast")
	W.tick(3600)
	check(z.hold.hell > 0, "the boss holds for its side")
	boss.damage[hero.id] = {total = 100}
	local p0 = W.players[1001].e.points
	registry.ChaosRealmWarDeath.onDeath(boss, nil, hero, hero)
	local gotBoss = W.players[1001].e.points - p0
	check(gotBoss == 400 or gotBoss == 520, "boss 400 points (+120 when it finishes a boss contract): " .. gotBoss)
	check(not z.boss.alive, "dead")
	eq(z.boss.respawnAt, clock + 6 * 3600, "respawn in 6 hours")
	local n0 = #spawned
	W.tick(60)
	eq(#spawned, n0, "no respawn before 6 hours")
	clock = clock + 6 * 3600 + 1
	W.tick(60)
	eq(#spawned, n0 + 1, "respawn after 6 hours")
	-- the bar turns: the other side's boss replaces it
	z.zp = {sky = 0, hell = 9000}
	z.hold = {sky = 0, hell = 0}
	local old = spawned[#spawned]
	W.tick(60)
	check(old.removed, "the old boss removed")
	eq(spawned[#spawned].name, "Fallen Seraph", "the Seraph when Hell leads")
	-- a tied bar: the third boss, the Chaos Angel, replaces it and holds for no one
	z.zp = {sky = 0, hell = 0}
	z.barStart = 0
	z.hold = {sky = 0, hell = 0}
	local seraph = spawned[#spawned]
	W.tick(60)
	check(math.abs(z.bar) <= cfg.boss.chaos.within, "the bar is tied (" .. z.bar .. ")")
	check(seraph.removed, "the seraph removed")
	eq(z.boss.side, "chaos", "the chaos boss stands")
	eq(spawned[#spawned].name, "Chaos Angel", "the Chaos Angel spawned")
	W.tick(3600)
	check(z.hold.sky == 0 and z.hold.hell == 0, "the Chaos Angel holds for no one")
	local angel = spawned[#spawned]
	angel.damage[hero.id] = {total = 100}
	local p1 = W.players[1001].e.points
	registry.ChaosRealmWarDeath.onDeath(angel, nil, hero, hero)
	local gotAngel = W.players[1001].e.points - p1
	check(gotAngel == 400 or gotAngel == 520, "the Chaos Angel pays the killer's side 400 points: " .. gotAngel)
	check(lastSent("toast") and lastSent("toast").text:find("Chaos Angel", 1, true), "the death toast names the Chaos Angel")
end

-- ---------------------------------------------------------------- the Frontier Field
do
	local sky, hell = {}, {}
	for i = 1, 10 do
		local a = mkPlayer("S" .. i, 2000 + i, 100 + i, 1600)
		W.stateOf(a).rec.side = "sky"
		sky[i] = a
		local b = mkPlayer("H" .. i, 3000 + i, 200 + i, 1600)
		W.stateOf(b).rec.side = "hell"
		hell[i] = b
	end
	-- the Field queue side
	eq((W.fieldSide(sky[1])), "sky", "Field side of a Heaven character")
	eq((W.fieldSide(hell[1])), "hell", "Field side of a Hell character")
	local low = mkPlayer("Low", 3900, 390, 1000)
	eq(select(2, W.fieldSide(low)), "level", "under the war level")
	local none = mkPlayer("None", 3901, 391, 1600)
	eq(select(2, W.fieldSide(none)), "side", "no side yet")
	none.storage[Chaos.storage.tester] = 1
	W.stateOf(none).rec.side = "sky"
	eq(select(2, W.fieldSide(none)), "tester", "a tester outside the closed mode")
	ChaosTesters = {closed = function() return true end}
	eq((W.fieldSide(none)), "sky", "a tester in the closed mode")
	ChaosTesters = nil
	local before = passCount("rw_field")
	eq(W.onFieldMatch({sky, hell}, 1), 10, "ten winners scored")
	eq(passCount("rw_field") - before, 10, "season pass: a Field win for each winner")
	check(passCount("rw_points") > 0, "season pass: the war points of the win")
	eq(W.players[2001].e.points, 200, "field win 200")
	eq(W.players[3001].e.points, 0, "loser nothing")
	W.onFieldMatch({sky, hell}, 1)
	W.onFieldMatch({sky, hell}, 1)
	W.onFieldMatch({sky, hell}, 1)
	eq(W.players[2001].e.points, 600, "three wins a week")
	eq(passCount("rw_field") - before, 30, "season pass: only the counted wins")
	eq(W.onFieldMatch({{sky[1]}, {hell[1]}}, 1), 0, "too small")
	local mixed = {}
	for i = 1, 10 do mixed[i] = sky[i] end
	mixed[10] = hell[10]
	eq(W.onFieldMatch({mixed, hell}, 2), 0, "a mixed team counts nothing")
	eq(W.onFieldMatch({sky, sky}, 1), 0, "same side counts nothing")
end

-- ---------------------------------------------------------------- claim, buff, settle
do
	responses[#responses + 1] = {"`reward` <> '' AND `claimed` = 0", {{week = 20261130, reward = "victory"}}}
	responses[#responses + 1] = {"ROW_COUNT()", {{n = 1}}}
	op(hero, "claim")
	eq(granted[#granted][2], 60, "victory tokens")
	check(hero.bank > 1000000, "chest gold to the bank")
	eq(hero.items[29856], 3, "orbs")
	check(lastSent("msg").ok, "chest message")
	check(queryHas("SET `claimed` = 1"), "claimed with a conditional update")
	responses[#responses + 1] = {"ROW_COUNT()", {{n = 0}}}
	local b0 = hero.bank
	op(hero, "claim")
	eq(hero.bank, b0, "a second claim gives nothing")
	-- buff from last week's victory
	responses[#responses + 1] = {"SELECT `reward` FROM", {{reward = "victory"}}}
	W.players[1001].buffWeek = nil
	local m = mkMonster("x", Position(1, 1, 7))
	eq(callbacks.onGainExperience(hero, m, 1000, 1000), 1050, "+5% xp")
	eq(ChaosLootConfig.rateMult({player = hero}), 1.05, "+5% loot rate")
	-- O1168: guild.lua hooks the same function; at every login each of the two put a wrapper of its own on the other
	ChaosWrapChain.wrap(ChaosLootConfig, "rateMult", "guild", function(res) res[1] = res[1] * 2 end)
	for _ = 1, 10 do
		W.wrapLoot()
		ChaosWrapChain.wrap(ChaosLootConfig, "rateMult", "guild", function(res) res[1] = res[1] * 2 end)
	end
	eq(ChaosLootConfig.rateMult({player = hero}), 2.1, "each bonus once after ten logins")
	ChaosWrapChain.wrap(ChaosLootConfig, "rateMult", "guild", function() end)
	eq(callbacks.onGainExperience(hero, hero, 1000, 1000), 1000, "not from a player")
	-- board
	responses[#responses + 1] = {"JOIN `players`", {{name = "Hero", points = 900, zones = "2:6,3:130", side = "sky"},
		{name = "Other", points = 100, zones = "2:50", side = "hell"}}}
	op(hero, "board", {zone = 2})
	local bd = lastSent("board")
	eq(bd.zone, 2, "board zone")
	eq(bd.rows[1].name, "Other", "zone top by zone points")
	op(hero, "board", {zone = 0})
	eq(lastSent("board").rows[1].name, "Hero", "whole war top")
	-- a queued side change, paid at the turn
	op(hero, "chooseSide", {side = "hell", confirm = true})
	eq(W.players[1001].rec.pending, "hell", "change queued")
	responses[#responses + 1] = {"WHERE `pending` <> ''", {{owner_id = 7, realm = 0, pending = "hell"}}}
	responses[#responses + 1] = {"ROW_COUNT()", {{n = 1}}}
	clock = ChaosTimezone.time({year = 2026, month = 12, day = 13, hour = 22, min = 30, sec = 0})
	sent = {}
	W.tick(60)
	check(lastSent("toast") and lastSent("toast").kind == "result", "the result at the Sunday freeze")
	eq(W.gain(hero, 50, "activity", 2), 0, "frozen: no points")
	clock = ChaosTimezone.time({year = 2026, month = 12, day = 14, hour = 6, min = 1, sec = 0})
	queries = {}
	W.tick(60)
	check(queryHas("INSERT IGNORE INTO `chaos_realmwar_weeks`"), "week row written")
	local ff = io.open(W.frontierPath)
	check(ff ~= nil, "Frontier owner file written")
	if ff then ff:close() os.remove(W.frontierPath) end
	local fz
	for i = #sent, 1, -1 do
		if type(sent[i]) == "table" and type(sent[i].zones) == "table" and sent[i].zones.sundered_heart then fz = sent[i].zones break end
	end
	check(fz ~= nil, "owner table encoded")
	if fz then
		eq(fz.sundered_heart, W.zones[5].owner ~= "" and W.zones[5].owner or "neutral", "centre owner in the file")
		eq(fz.broken_bridge, "neutral", "an unowned zone is neutral")
	end
	check(queryHas("'victory', 'consolation'"), "chests set")
	check(queryHas("`balance` >= 300"), "tokens taken for the change")
	eq(W.sides["7:0"].side, "hell", "side changed at the turn")
	eq(W.sides["7:0"].used, 1, "one change used")
	eq(W.last.week, 20261207, "last week")
	eq(W.last.winner, "sky", "sky won")
	eq(W.lastLoser, "hell", "hell gets the bonus")
	eq(W.zones[5].week, 20261214, "zones on the new week")
	eq(W.zones[5].zp.sky, 0, "zone points reset")
	-- the next week's state of the hero is clean
	local P = W.stateOf(hero)
	eq(P.e.week, 20261214, "new week entry")
	eq(P.e.points, 0, "new week points")
	eq(P.rec.side, "hell", "the side paid for")
	eq(P.weekSide, nil, "and no side of last week kept for the character that stayed online (O1168)")
	-- points not written yet when the week turns are written before their entry is replaced
	P.e.week, P.e.points, P.dirty = 20261207, 77, true
	queries = {}
	eq(W.stateOf(hero).e.points, 0, "a new entry")
	check(queryHas("INSERT INTO `chaos_realmwar_points`"), "last week's points went to the table first")
end

-- ---------------------------------------------------------------- season rewards (O864 phase 5)
do
	-- season 1 settled (12 weeks, Heaven won 8); the hero qualified 10 weeks for Heaven
	local wrows, mrows, wk = {}, {}, 20261207
	for i = 1, 12 do
		wrows[#wrows + 1] = {week = wk, season = 1, winner = i <= 8 and "sky" or "hell"}
		if i <= 10 then mrows[#mrows + 1] = {week = wk, side = "sky", reward = "victory"} end
		wk = tonumber(ChaosTimezone.date("%Y%m%d", ChaosTimezone.time({year = math.floor(wk / 10000), month = math.floor(wk / 100) % 100, day = wk % 100 + 7, hour = 12})))
	end
	clock = ChaosTimezone.time({year = 2027, month = 3, day = 3, hour = 12, min = 0, sec = 0}) -- season 2, week 1
	responses[#responses + 1] = {"SELECT `week`, `season`, `winner` FROM `chaos_realmwar_weeks`", wrows}
	responses[#responses + 1] = {"SELECT `week`, `side`, `reward` FROM `chaos_realmwar_points`", mrows}
	W.seasonCache = {}
	local res = W.seasonResultsOf(hero)
	eq(#res, 1, "one finished season")
	eq(res[1].frame, "gold", "gold frame")
	local titles = titleSources.realmwar(hero)
	eq(titles[1].text, "Herald of Heaven", "the season title through ChaosTitles")
	eq(titles[1].frame, "gold", "with the gold plate")
	eq(W.syncSeason(hero), 1, "the wings unlocked")
	eq(grants[1].key, "rw_wings_heaven", "Heaven's wings")
	eq(grants[1].source, "realmwar", "source realmwar")
	eq(grants[1].acc, 7, "for the hero's account")
	check(hero.msgs[#hero.msgs]:find("unlocked for your account", 1, true) ~= nil, "the player is told")
	eq(W.syncSeason(hero), 0, "a second sync grants nothing")
	eq(#grants, 1, "granted once")
	-- the Field action of the window joins the Field queue
	local joined
	ChaosBattleground = {join = function(p, role, mode) joined = {p = p, role = role, mode = mode} return true end}
	op(hero, "field")
	check(joined and joined.p == hero and joined.mode == "field", "the window's Field button joins the Field queue")
	ChaosBattleground = nil
end

-- staff
talks["/realmwar"].onSay(hero, "/realmwar", "Alt, sky")
eq(W.sides["7:0"].side, "sky", "staff sets a side")
check(hero.msgs[#hero.msgs]:find("Realm War week", 1, true) ~= nil, "staff summary")
registry.ChaosRealmWarLogout.onLogout(hero)
eq(W.players[1001], nil, "logout drops the state")

print(string.format("realmwar_engine_test: %s (%d checks)", failures == 0 and "OK" or (failures .. " FAILED"), count))
if failures > 0 then
	os.exit(1)
end
