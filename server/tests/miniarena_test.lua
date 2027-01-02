-- Run from the server/ folder: luajit tests/miniarena_test.lua (and lua5.3; CI runs both)
-- The arena games of the scheduled mini-events (O1349, server/README.md "Scheduled mini-events (O829)", Arena games):
--   miniarena_core.lua  the room, the ramp (never easier), safe tiles in reach, a way out of every burn, the chasers, the last one
--                       standing, a game alone, the others leaving
--   miniarena.lua with minievents.lua on a mocked engine and a clock of its own: the room built once and never over a tile of the
--                       map, who may come in, one speed and the old one back, no damage / death / push / spell / item on the
--                       floor, out and home, rewards, logout, no connection, server save, staff stop, a failed chaser, a crash
--                       login, a game alone, an arena nobody joined

local checks, failures = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

local cfg = dofile("data/scripts/chaos/minievents_config.lua")
local A = dofile("data/scripts/chaos/miniarena_core.lua")
dofile("data/lib/chaos_speed.lua")
local ar = cfg.arena
-- a random source of our own: the same numbers under every interpreter
local seed = 7
local function rng(a, b)
	seed = (seed * 16807) % 2147483647
	return a + seed % (b - a + 1)
end

-- ---------------------------------------------------------------- the room
eq(#A.footprint(ar), (ar.w + 2) * (ar.h + 2), "the footprint has floor and walls")
eq(A.toRoom(ar, {x = 6401, y = 6401, z = 7}), 1, "the first floor tile")
eq(A.toRoom(ar, {x = 6400, y = 6401, z = 7}), nil, "a wall is no floor")
eq(A.toRoom(ar, {x = 6401, y = 6401, z = 6}), nil, "another floor of the map")
check(A.inBox(ar, {x = 6414, y = 6412, z = 7}) and not A.inBox(ar, {x = 6415, y = 6412, z = 7}), "the box ends at the far wall")
check(ar.w <= 15 and ar.h <= 11, "the whole room is on the screen from its middle")
for i = 1, 60 do
	local t = A.arrival(ar, i)
	check(t.x >= 1 and t.y >= 1 and t.x <= ar.w and t.y <= ar.h, "arrival " .. i .. " on the floor")
end
check(ChaosSpeed.stepDuration(ar.speed) <= ar.stepMs, "stepMs is not under a real step at the arena's speed")

-- ---------------------------------------------------------------- the ramp: never easier from round to round
for kind, k in pairs(cfg.kinds) do
	if k.arena then
		for r = 1, 40 do
			local a, b = A.round(k.arena, r), A.round(k.arena, r + 1)
			check(a.ms >= 1000, kind .. " round " .. r .. " has a length")
			check((b.count or 0) >= (a.count or 0) and (b.periodMs or 0) <= (a.periodMs or 0), kind .. " chasers " .. r)
			check((b.safe or 0) <= (a.safe or 0) and (b.safe or 1) >= 1, kind .. " safe tiles " .. r)
			check((b.share or 0) >= (a.share or 0) and (b.everyMs or 0) <= (a.everyMs or 0), kind .. " burns " .. r)
			check((b.warnMs or 0) <= (a.warnMs or 0), kind .. " warning " .. r)
		end
		check(A.secondsTo(k.arena, k.fullRounds) + cfg.openSeconds < k.minutes * 60, kind .. ": the full gold is in reach")
	end
end
eq(A.round(cfg.kinds.safetiles.arena, 30).safe, 1, "one safe tile at the end")
check(A.round(cfg.kinds.survival.arena, 30).periodMs > ar.stepMs, "a player outruns a chaser at any time")
check(A.round(cfg.kinds.firerain.arena, 30).warnMs >= ar.stepMs + 400, "a step out of a burn is in time at any time")

-- ---------------------------------------------------------------- safe tiles in reach, a way out of every burn
for i = 1, 60 do
	local players = {[1] = {x = rng(1, ar.w), y = rng(1, ar.h)}}
	local tiles = A.safeTiles(ar, 1, 2800, players, rng)
	check(A.worstWalk(tiles, players) * ar.stepMs + ar.reactMs <= 2800, "the last safe tile can be walked to (" .. i .. ")")
end
local fire = cfg.kinds.firerain.arena
for i = 1, 60 do
	local players, set, busy = {}, {}, {}
	for g = 1, 6 do
		players[g] = {x = rng(1, ar.w), y = rng(1, ar.h)}
	end
	for _ = 1, 20 do
		busy[A.key(rng(1, ar.w), rng(1, ar.h))] = true
	end
	local tiles = A.burnTiles(ar, fire, 0.35, players, busy, rng)
	check(#tiles <= math.floor(ar.w * ar.h * 0.35 + 0.5) + 6, "no more tiles than the share")
	for _, t in ipairs(tiles) do
		check(not set[A.key(t.x, t.y)], "a tile once")
		set[A.key(t.x, t.y)] = true
	end
	for g, p in pairs(players) do
		local free = not set[A.key(p.x, p.y)]
		for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
			local x, y = p.x + d[1], p.y + d[2]
			free = free or (x >= 1 and y >= 1 and x <= ar.w and y <= ar.h and not set[A.key(x, y)])
		end
		check(free, "player " .. g .. " keeps a tile at hand (" .. i .. ")")
	end
end

-- ---------------------------------------------------------------- whole games on the core
-- play(kind, players, move): steps of 200 ms; move(s, guid, p) may return a new place. -> rounds scored by guid, order of outs, s
local function play(kind, players, move, seconds)
	local s = A.new(ar, cfg.kinds[kind].arena, 0, players)
	local rounds, outs, winner = {}, {}, nil
	for t = 0, seconds * 1000, 200 do
		for guid, p in pairs(players) do
			players[guid] = move and move(s, guid, p, t) or p
		end
		for _, e in ipairs(A.step(s, t, players, rng)) do
			if e.do_ == "scored" then
				for guid in pairs(players) do
					rounds[guid] = (rounds[guid] or 0) + 1
				end
			elseif e.do_ == "out" then
				players[e.guid] = nil
				outs[#outs + 1] = e.guid
			elseif e.do_ == "win" then
				winner = e.guid
			end
		end
		if s.over then
			break
		end
	end
	return rounds, outs, s, winner
end
for _, kind in ipairs({"survival", "safetiles", "firerain"}) do
	-- somebody who stands still is out soon: no anti-AFK clock is needed
	local worst = 0
	for _ = 1, 12 do
		local rounds, outs, s = play(kind, {[1] = {x = 7, y = 6}}, nil, 300)
		eq(#outs, 1, kind .. ": alone and standing still: out")
		check(s.over, kind .. ": the game ends with its only player")
		worst = math.max(worst, rounds[1] or 0)
	end
	check(worst < 12, kind .. ": standing still never brings the full gold (" .. worst .. ")")
end
-- the last one standing wins at once
do
	local _, outs, s, winner = play("safetiles", {[1] = {x = 1, y = 1}, [2] = {x = 13, y = 11}}, function(s, guid, p)
		local b = guid == 2 and s.burns[1]
		return b and b.tiles[1] or p
	end, 300)
	check(s.over and winner == 2 and outs[1] == 1, "two players: the one on the safe tile wins")
end
-- a player that follows the marks lives much longer than one that does not
do
	local rounds = play("safetiles", {[1] = {x = 7, y = 6}}, function(s, _, p)
		return s.burns[1] and s.burns[1].tiles[1] or p
	end, 300)
	check(rounds[1] >= 40, "safe tiles alone: played to the end of the time (" .. tostring(rounds[1]) .. ")")
end
-- the others left: the last one goes on alone
do
	local players = {[1] = {x = 7, y = 6}, [2] = {x = 8, y = 6}}
	local s = A.new(ar, cfg.kinds.safetiles.arena, 0, players)
	A.step(s, 2000, players, rng)
	players[2] = nil
	local over
	for _, e in ipairs(A.step(s, 2200, players, rng)) do
		over = over or e.do_ == "over"
	end
	check(not over and not s.over, "the other one logged out: no win for it, the game goes on")
end
-- chasers: one a tile, straight steps, on the floor
do
	local players = {[1] = {x = 7, y = 6}}
	local s, at = A.new(ar, cfg.kinds.survival.arena, 0, players), {}
	s.solo = true
	for t = 0, 120000, 200 do
		players[1] = players[1] or {x = rng(1, ar.w), y = rng(1, ar.h)}
		for _, e in ipairs(A.step(s, t, players, rng)) do
			if e.do_ == "spawn" then
				at[e.id] = {e.x, e.y}
			elseif e.do_ == "out" then
				players[1] = nil
			elseif e.do_ == "move" then
				check(math.abs(at[e.id][1] - e.x) + math.abs(at[e.id][2] - e.y) == 1, "one straight step")
				at[e.id] = {e.x, e.y}
			end
		end
		s.over = false
		local seen = {}
		for _, c in ipairs(s.chasers) do
			check(not seen[A.key(c.x, c.y)] and c.x >= 1 and c.y >= 1 and c.x <= ar.w and c.y <= ar.h, "a chaser has its own floor tile")
			seen[A.key(c.x, c.y)] = true
		end
	end
	eq(#s.chasers, 14, "fourteen chasers at the end")
end
eq(A.speedDelta(900, 350), -550, "a fast one is slowed")
eq(A.speedDelta(220, 350), 130, "a slow one is carried")

-- ================================================================ the engine on a mock
local clock = 1796169600 * 1000 -- ms
os.time = function(t)
	return math.floor(clock / 1000)
end
os.mtime = function()
	return clock
end
math.random = function(a, b)
	if not a then
		return rng(0, 999) / 1000
	end
	return b and rng(a, b) or rng(1, a)
end
local events, globals, talks, callbacks = {}, {}, {}, {}
local queue = {}
function addEvent(fn, ms, ...)
	queue[#queue + 1] = {at = clock + ms, fn = fn, args = {...}}
end
local tiles, npcs, online, monsters = {}, {}, {}, {}
local function tkey(p)
	return p.x .. "," .. p.y .. "," .. p.z
end
function Position(x, y, z)
	return {x = x, y = y, z = z, sendMagicEffect = function() end}
end
local function copy(p)
	return Position(p.x, p.y, p.z)
end
TILESTATE_PROTECTIONZONE = 1
local function addTile(pos, pz)
	local t = {items = {}, pz = pz}
	function t:getGround() return self.items[1] end
	function t:hasFlag(f) return f == 1 and self.pz == true end
	tiles[tkey(pos)] = t
	return t
end
function Tile(pos)
	return tiles[tkey(pos)]
end
for x = 90, 110 do
	for y = 90, 110 do
		addTile({x = x, y = y, z = 7}, true).items[1] = "ground"
	end
end
addTile({x = 200, y = 200, z = 7}, false).items[1] = "ground"
local function event(store)
	return function(name)
		local ev = {name = name}
		function ev:register() store[name] = self end
		function ev:type() end
		function ev:interval() end
		function ev:separator() end
		return ev
	end
end
CreatureEvent, GlobalEvent, TalkAction = event(events), event(globals), event(talks)
EventCallback = setmetatable({}, {__newindex = function(_, k, v) callbacks[k] = v end, __index = {register = function() end}})
MESSAGE_EVENT_ADVANCE, MESSAGE_INFO_DESCR, MESSAGE_STATUS_SMALL = 19, 22, 23
COMBAT_HEALING, COMBAT_PHYSICALDAMAGE, CONDITION_INFIGHT = 128, 1, 9
RETURNVALUE_NOERROR, RETURNVALUE_NOTPOSSIBLE = 0, 1
json = {encode = function() return "{}" end, decode = function() return {} end}

local broadcasts, npcFails, creates = {}, false, 0
Game = {
	getPlayers = function()
		local out = {}
		for _, p in pairs(online) do
			out[#out + 1] = p
		end
		table.sort(out, function(a, b) return a.guid < b.guid end)
		return out
	end,
	broadcastMessage = function(text) broadcasts[#broadcasts + 1] = tostring(text) end,
	createTile = function(pos, dynamic, kind)
		creates = creates + 1
		eq(kind, nil, "never a PvP tile")
		return addTile(pos, false)
	end,
	createItem = function(id, n, pos)
		local t = Tile(pos)
		t.items[#t.items + 1] = id
		return {}
	end,
	createNpc = function(name, pos)
		if npcFails then
			return nil
		end
		eq(name, "Soot Rat", "the chaser's name")
		local id = 500000 + #npcs + 1
		local n = {id = id, pos = copy(pos)}
		function n:getId() return self.id end
		function n:teleportTo(p) self.pos = copy(p) return true end
		function n:remove() npcs[self.id - 500000] = false end
		npcs[#npcs + 1] = n
		return n
	end,
	getSpectators = function()
		return monsters
	end
}
function Npc(id)
	return npcs[(id or 0) - 500000] or nil
end
local function liveNpcs()
	local n = 0
	for _, v in ipairs(npcs) do
		n = n + (v and 1 or 0)
	end
	return n
end
local bank = {}
local function newPlayer(guid, name, level, speed)
	local p = {id = 1000 + guid, guid = guid, name = name, level = level, speed = speed, hp = 100, st = {}, msgs = {}, items = {},
		pos = Position(95 + guid, 100, 7), ip = 1, group = 1, ev = {}}
	function p:getId() return self.id end
	function p:getGuid() return self.guid end
	function p:getName() return self.name end
	function p:getLevel() return self.level end
	function p:isPlayer() return true end
	function p:isMonster() return false end
	function p:isPzLocked() return self.pzLocked == true end
	function p:hasCondition() return false end
	function p:getIp() return self.ip end
	function p:getHealth() return self.hp end
	function p:getMaxHealth() return 100 end
	function p:setHealth(n) self.hp = n end
	function p:getPosition() return copy(self.pos) end
	function p:teleportTo(pos)
		if not Tile(pos) then
			return false
		end
		self.pos = copy(pos)
		return true
	end
	function p:getSpeed() return self.speed end
	function p:changeSpeed(d) self.speed = self.speed + d end
	function p:getTown() return {getTemplePosition = function() return Position(90, 90, 7) end} end
	function p:getGroup()
		local me = self
		return {getId = function() return me.group end, getAccess = function() return me.group >= 4 end}
	end
	function p:getStorageValue(k) return self.st[k] or -1 end
	function p:setStorageValue(k, v) self.st[k] = v end
	function p:sendTextMessage(_, text) self.msgs[#self.msgs + 1] = tostring(text) end
	function p:sendCancelMessage(text) self.cancel = tostring(text) end
	function p:sendExtendedOpcode() end
	function p:registerEvent(n) self.ev[n] = true end
	function p:unregisterEvent(n) self.ev[n] = nil end
	function p:getBankBalance() return bank[self.guid] or 0 end
	function p:setBankBalance(v) bank[self.guid] = v end
	function p:getInbox() return nil end
	function p:showTextDialog(_, text) self.dialog = text end
	return p
end
function Player(x)
	for _, p in pairs(online) do
		if p.guid == x or p.id == x or p.name == x then
			return p
		end
	end
	return nil
end
function Creature() return nil end
function ItemType(id)
	return {getName = function() return "item " .. id end}
end
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
dofile("data/scripts/chaos/arenalook_core.lua")
Chaos.giveItem = function(player, id, n)
	player.items[id] = (player.items[id] or 0) + n
	return n
end
local multi = {}
Chaos.isMultiClient = function(player) return multi[player.guid] == true end
local precast
ChaosSpellEvents = {set = function(kind, key, fn) precast = fn end}
ChaosDepot = {onMoveItem = function() return 0 end}
local marks = {}
ChaosTelegraph = {
	open = function(id, list, o) marks[#marks + 1] = {id = id, tiles = list, o = o} return marks[#marks] end,
	draw = function() end, closePrefix = function(p) marks.closed = p end
}
local statusTmp = os.tmpname()
Chaos.miniEventsConfig = dofile("data/scripts/chaos/minievents_config.lua")
Chaos.miniEventsConfig.statusFile = statusTmp
Chaos.miniEventsConfig.enabled = false -- only the staff starts of this test
local realPrint = print
local quiet = function() end
dofile("data/scripts/chaos/miniarena.lua")
dofile("data/scripts/chaos/minievents.lua")
local X, V, M = ChaosMiniArena, ChaosMiniEvents, ChaosMiniEventsCore
local kinds = Chaos.miniEventsConfig.kinds
local tick = globals.ChaosMiniEventSchedule

-- the clock: 100 ms steps, the loop's events and the schedule's second; each(t) plays the players
local sinceTick = 0
local function run(ms, each)
	local stop = clock + ms
	while clock < stop do
		clock = clock + 100
		if each then
			each()
		end
		local due = {}
		for i = #queue, 1, -1 do
			if queue[i].at <= clock then
				due[#due + 1] = table.remove(queue, i)
			end
		end
		print = quiet
		for _, e in ipairs(due) do
			e.fn((unpack or table.unpack)(e.args))
		end
		sinceTick = sinceTick + 100
		if sinceTick >= 1000 then
			sinceTick = 0
			tick.onThink(1000)
		end
		print = realPrint
	end
end
local function start(kind)
	print = quiet
	local ok, why = V.start(M.adhoc(Chaos.miniEventsConfig, kind, os.time()))
	print = realPrint
	return ok, why
end
local function home(p, what)
	check(not X.at(p.pos), what .. ": out of the arena")
	eq(p.speed, p.speed0, what .. ": its own speed again")
	check(p.ev.ChaosMiniArenaHealth == nil, what .. ": no arena events left")
end
local function person(guid, name, level, speed)
	local p = newPlayer(guid, name, level, speed)
	p.speed0 = speed
	online[#online + 1] = p
	return p
end
local ann, bob = person(1, "Ann", 8, 220), person(2, "Bob", 2000, 1400)

-- a tile of the map in the way: nothing is built, the event does not start
addTile({x = 6405, y = 6405, z = 7}, false)
local ok = start("firerain")
check(not ok and V.run == nil and creates == 0, "never built over a tile that is there")
tiles["6405,6405,7"] = nil

-- who may come in
eq(start("firerain"), true, "started")
eq(creates, 15 * 13, "the room is built once")
local function refused(p, what)
	local joined, why = V.join(p)
	check(joined == false and why ~= nil and not X.isInside(p), what)
end
local kid, cid = person(3, "Kid", 7, 200), person(4, "Cid", 50, 300)
refused(kid, "level 7 is under the level")
cid.pos = Position(200, 200, 7)
refused(cid, "only from a protection zone")
cid.pos = Position(99, 100, 7)
cid.pzLocked = true
refused(cid, "not out of a fight")
cid.pzLocked = nil
multi[4] = true
refused(cid, "no second character")
multi[4] = nil
Chaos.registerInstance("testplace", {label = "x", inside = function(p) return p == cid end})
refused(cid, "not out of another instance")
Chaos.registerInstance("testplace", {label = "x", inside = function() return false end})
Chaos.miniEventsConfig.arena.maxPlayers = 0
refused(cid, "full")
Chaos.miniEventsConfig.arena.maxPlayers = 50
local cargoAsked = 0
Chaos.cargoBlock = function(p) cargoAsked = cargoAsked + 1; return p == cid and "cargo" or nil end
refused(cid, "not with a caravan cargo (O1353): it would be lost in there")
cid.pzLocked = true
refused(cid, "a fight refuses first")
eq(cargoAsked, 1, "so the cargo is only asked for when nothing else stands in the way")
cid.pzLocked = nil
Chaos.cargoBlock = nil

-- inside: one speed, no harm, nothing else decides
eq(V.join(ann), true, "level 8 is in")
eq(V.join(bob), true, "level 2000 is in")
eq(V.join(bob), true, "twice is once")
eq(X.count(), 2, "two inside")
check(X.at(ann.pos) and X.at(bob.pos), "in the room")
eq(ann.speed, 350, "one speed")
eq(bob.speed, 350, "for both")
bob.speed = bob.speed + 300 -- a haste or a mount
run(300)
eq(bob.speed, 350, "haste changes nothing")
bob.speed = bob.speed - 300 -- and ends
local health, prepare = events.ChaosMiniArenaHealth.onHealthChange, events.ChaosMiniArenaPrepareDeath.onPrepareDeath
eq(health(ann, nil, -500, COMBAT_PHYSICALDAMAGE, -20, 2), 0, "no damage")
eq(health(ann, nil, 50, COMBAT_HEALING, 0, 0), 50, "healing passes")
ann.hp = 0
eq(prepare(ann, nil), false, "nobody dies")
eq(ann.hp, 1, "alive")
eq(precast(ann), false, "no spells inside")
eq(precast(cid), true, "spells outside")
eq(callbacks.onMoveCreature(bob, ann, ann.pos, ann.pos), false, "no pushing inside")
eq(callbacks.onMoveCreature(bob, cid, cid.pos, cid.pos), true, "pushing outside as before")
eq(ChaosDepot.onMoveItem(ann, {}, 1, ann.pos, ann.pos), RETURNVALUE_NOTPOSSIBLE, "nothing is laid on the floor")
eq(ChaosDepot.onMoveItem(ann, {}, 1, ann.pos, Position(95, 100, 7)), 0, "elsewhere as before")
eq(ChaosDepot.onMoveItem(ann, {}, 1, ann.pos, nil), 0, "a move without a place")
local wolf = {removed = false, isMonster = function() return true end, getPosition = function() return ann.pos end}
function wolf:remove() self.removed = true end
monsters = {wolf}
cid.pos = copy(ann.pos) -- a stranger gets in
run(1200)
check(wolf.removed, "a summon is sent away")
monsters = {}
check(not X.at(cid.pos), "a stranger is sent home")
cid.pos = Position(99, 100, 7)

-- the fire: Ann steps out of it, Bob stands still until he is hit
local function dodge(p)
	local s = X.session
	if not (s and s.game and X.isInside(p)) then
		return
	end
	local x, y = A.toRoom(ar, p.pos)
	local hot = {}
	for _, b in ipairs(s.game.burns) do
		for k in pairs(b.set) do
			hot[k] = true
		end
	end
	if hot[A.key(x, y)] then
		for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
			local nx, ny = x + d[1], y + d[2]
			if nx >= 1 and ny >= 1 and nx <= ar.w and ny <= ar.h and not hot[A.key(nx, ny)] then
				local t = A.toMap(ar, nx, ny)
				p.pos = Position(t.x, t.y, t.z)
				return
			end
		end
	end
end
run(61000, function() dodge(ann) end)
check(V.run and V.run.phase == "running" and X.session.game ~= nil, "the game runs after the open minute")
eq((V.join(cid)), false, "the door is closed")
check(#marks > 0 and marks[1].o.color == "red" and marks[1].o.ms >= 1000, "red floor marks with their time")
run(299000, function() dodge(ann) end)
eq(V.run, nil, "over")
eq(X.session, nil, "nothing left of the session")
home(ann, "Ann")
home(bob, "Bob")
eq(tkey(bob.pos), "97,100,7", "Bob where he stood")
check((bank[1] or 0) > 0 and ann.items[29857] ~= nil, "level 8 won the first place's reward")
check(marks.closed ~= nil, "the marks are closed")
check(broadcasts[#broadcasts]:find("Top: Ann") ~= nil, "Ann is first: " .. broadcasts[#broadcasts])

-- the chasers; a logout in the middle keeps the rounds and the character is saved at home
start("survival")
V.join(ann) V.join(bob) V.join(cid)
run(66000)
check(liveNpcs() >= 3, "the chasers are there")
if X.isInside(bob) then
	events.ChaosMiniArenaLogout.onLogout(bob)
	events.ChaosMiniEventLogout.onLogout(bob)
end
home(bob, "Bob after his logout")
ann.ip = 0 -- Ann's line is cut
run(4000)
home(ann, "Ann without a connection")
ann.ip = 1
check(X.session ~= nil or V.run == nil, "the others play on")
run(300000)
eq(V.run, nil, "the swarm is over")
eq(liveNpcs(), 0, "no chaser stays")
home(cid, "Cid")

-- alone: a whole game on the green tiles, to the end of the time
bank[2] = 0
bob.st = {}
start("safetiles")
V.join(bob)
run(365000, function()
	local s = X.session
	local b = s and s.game and s.game.burns[1]
	if b then
		local t = A.toMap(ar, b.tiles[1].x, b.tiles[1].y)
		bob.pos = Position(t.x, t.y, t.z)
	end
end)
eq(V.run, nil, "a game alone ends")
home(bob, "Bob alone")
check(bank[2] > 0, "and pays")
eq(bob.st[cfg.storage.count], 1, "one of the day's rewards")

-- nobody came
start("firerain")
run(63000)
eq(V.run, nil, "an arena nobody joined ends at once")

-- staff stop, the server save, a chaser that cannot be made, a failing tick: always everybody home
local function emptied(what, kind, break_)
	print = quiet
	start(kind)
	V.join(ann) V.join(bob)
	print = realPrint
	run(kind == "survival" and 63500 or 61500)
	check(V.run ~= nil, what .. ": was running")
	break_()
	run(1500)
	eq(V.run, nil, what .. ": the event ended")
	eq(X.session, nil, what .. ": no session")
	home(ann, what .. " Ann")
	home(bob, what .. " Bob")
	eq(liveNpcs(), 0, what .. ": no chaser")
end
emptied("staff stop", "survival", function() print = quiet V.finish("stopped") print = realPrint end)
emptied("server save", "safetiles", function() ChaosServerSave = {cd = {lockAt = os.time()}} end)
ChaosServerSave = nil
local realStep = A.step
emptied("a failing tick", "firerain", function() A.step = function() error("boom") end end)
A.step = realStep
emptied("a chaser removed", "survival", function()
	for i, n in ipairs(npcs) do
		if n then
			n:remove()
		end
	end
end)
npcFails = true
start("survival")
V.join(ann)
run(63000)
eq(V.run, nil, "no NPC file: the event stops, no chaser nobody can see")
home(ann, "no NPC file")
npcFails = false

-- the place somebody came from is gone: the temple
start("firerain")
ann.pos = Position(105, 105, 7)
V.join(ann)
tiles["105,105,7"] = nil
print = quiet
V.finish("stopped")
print = realPrint
eq(tkey(ann.pos), "90,90,7", "the temple when the old place is gone")

-- the event is forgotten (a reload that lost it): the watch empties the room; the loop died: it is started again
start("firerain")
V.join(ann)
queue = {}
run(5000)
check(X.session ~= nil and clock - X.session.tickAt < 1000, "a dead loop runs again")
V.run = nil
run(1100)
home(ann, "a room without an event")

-- a crash: saved inside, sent to the temple at the login
ann.pos = Position(6405, 6405, 7)
events.ChaosMiniArenaLogin.onLogin(ann)
eq(tkey(ann.pos), "90,90,7", "never logged in inside")

-- a shutdown with players inside
start("firerain")
V.join(ann)
globals.ChaosMiniArenaShutdown.onShutdown()
home(ann, "shutdown")
V.run = nil

os.remove(statusTmp)
print(string.format("miniarena_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
