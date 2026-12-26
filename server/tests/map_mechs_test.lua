-- Run from the server/ folder: luajit tests/map_mechs_test.lua (or lua5.3; CI runs both)
-- Mechanisms of a sent map (O1147): the rules of map_mechs_core.lua, then map_mechs.lua on a mocked engine: inert without the data file or
-- on another map; startup sets the action ids; a lever opens its wall, the wall closes, moves who stands in it and puts the lever up; a wall
-- of three levers with an order; a chest once a character, its mark, its level, the inbox; a door by item, by chest and by level, the way
-- out free; a passage not in a fight; a trap that never kills, once per `secs`; an ambush that is no farm; every text has its pt-BR.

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
local globals, steps, actions, timers = {}, {}, {}, {}
function GlobalEvent(name)
	return {register = function(self) globals[name] = self end}
end
function MoveEvent()
	return {type = function() end, aid = function(self, a) steps[a] = self end, register = function() end}
end
function Action()
	return {aid = function(self, a) actions[a] = self end, register = function() end}
end
function addEvent(f, ms, ...) timers[#timers + 1] = {f = f, ms = ms, args = {...}} end
local function fire(ms)
	local now, left = timers, {}
	timers = {}
	for _, t in ipairs(now) do
		if t.ms <= ms then
			t.f((table.unpack or unpack)(t.args))
		else
			left[#left + 1] = t
		end
	end
	for _, t in ipairs(left) do timers[#timers + 1] = t end
end
local clock = 1000000
os.time = function() return clock end -- luacheck: ignore

local MAP = "world"
configKeys = {MAP_NAME = "MAP_NAME"}
configManager = {getString = function() return MAP end}
ItemType = function(id) return {getName = function() return "thing " .. id end, isStackable = function() return true end} end
local fighting = {}
Chaos.inCombat = function(p) return fighting[p] == true end
Chaos.limited = function() return false end

local function key(p) return p.x .. "," .. p.y .. "," .. p.z end
Position = function(x, y, z)
	return {x = x, y = y, z = z, sendMagicEffect = function() end}
end
local tiles, creatures = {}, {}
local function mkItem(id, p)
	local it = {id = id, aid = 0}
	function it:getId() return self.id end
	function it:getActionId() return self.aid end
	function it:setActionId(a) self.aid = a end
	function it:transform(to) self.id = to end
	function it:remove()
		local t = tiles[key(p)]
		for i, o in ipairs(t.items) do if o == self then table.remove(t.items, i) return end end
	end
	return it
end
local SOLID = {[1050] = true, [1209] = true, [1740] = true}
local function put(id, p)
	local it = mkItem(id, p)
	table.insert(tiles[key(p)].items, it)
	return it
end
Tile = function(p)
	local t = tiles[key(p)]
	return t and {
		getGround = function() return t.ground end,
		getItems = function() return t.items end,
		getItemById = function(_, id) for _, it in ipairs(t.items) do if it.id == id then return it end end end,
		getCreatures = function()
			local out = {}
			for _, c in pairs(creatures) do if key(c.pos) == key(p) then out[#out + 1] = c end end
			return out
		end,
		hasFlag = function() return t.pz == true end,
		queryAdd = function()
			for _, it in ipairs(t.items) do if SOLID[it.id] then return RETURNVALUE_NOTPOSSIBLE end end
			return RETURNVALUE_NOERROR
		end
	}
end
for x = 100, 130 do
	for y = 100, 110 do
		tiles[x .. "," .. y .. ",7"] = {ground = mkItem(4526), items = {}}
	end
end
local nextId = 0
Creature = function(id) return creatures[id] end
local called = {}
Game = {
	createItem = function(id, _, p) return put(id, p) end,
	createMonster = function(name, p)
		nextId = nextId + 1
		local id = nextId
		creatures[id] = {pos = p, getId = function() return id end, remove = function() creatures[id] = nil end}
		called[#called + 1] = name
		return creatures[id]
	end
}
local function mkPlayer(x, y)
	nextId = nextId + 1
	local p = {guid = nextId, pos = Position(x, y, 7), store = {}, bag = {}, box = {}, bank = 0, hp = 1000, level = 100, msgs = {}}
	function p:getPlayer() return self end
	function p:getGuid() return self.guid end
	function p:getPosition() return self.pos end
	function p:teleportTo(q) self.pos = q end
	function p:getLevel() return self.level end
	function p:getStorageValue(k) return self.store[k] or -1 end
	function p:setStorageValue(k, v) self.store[k] = v end
	function p:getItemCount(id) return self.bag[id] or 0 end
	function p:addItem(id, c) if not self.full then self.bag[id] = (self.bag[id] or 0) + c end end
	function p:removeItem(id, c) if (self.bag[id] or 0) < c then return false end self.bag[id] = self.bag[id] - c return true end
	function p:getInbox() return {addItem = function(_, id, c) p.box[id] = (p.box[id] or 0) + c return true end} end
	function p:getBankBalance() return self.bank end
	function p:setBankBalance(v) self.bank = v end
	function p:getHealth() return self.hp end
	function p:getMaxHealth() return 1000 end
	function p:addHealth(kind, v) self.hp, self.hurt = self.hp + v, kind end
	function p:sendTextMessage(_, text) self.msgs[#self.msgs + 1] = text end
	creatures[p.guid] = p
	return p
end

-- ---------------------------------------------------------------- the data
local DATA = {id = "world", maps = {{id = "ilha", slot = 3, level = 50, mechs = {
	{k = "lever", n = 1, at = {101, 101, 7}, id = 1945},
	{k = "wall", n = 2, tiles = {{105, 101, 7, 1050}, {105, 102, 7, 1050}}, levers = {1}, ordered = false, secs = 60},
	{k = "chest", n = 3, at = {107, 101, 7}, id = 1740, i = 2, u = 777, level = 60, gold = 500, items = {{2400, 1}, {7618, 5}}},
	{k = "door", n = 4, at = {110, 105, 7}, id = 1209, inside = {110, 104, 7}, outside = {110, 106, 7}, need = {item = {2089, 1}, take = true}},
	{k = "door", n = 5, at = {113, 105, 7}, id = 1209, inside = {113, 104, 7}, outside = {113, 106, 7}, need = {chest = 3}},
	{k = "door", n = 6, at = {116, 105, 7}, id = 1209, inside = {116, 104, 7}, outside = {116, 106, 7}, need = {level = 200}},
	{k = "passage", n = 7, at = {120, 101, 7}, id = 1740, to = {125, 105, 7}},
	{k = "trap", n = 8, tiles = {{101, 105, 7}, {102, 105, 7}}, pct = 20, element = "fire", secs = 3},
	{k = "ambush", n = 9, tiles = {{122, 107, 7}}, m = {{"Rat", 2}, {"Wolf", 1}}, r = 2, secs = 300},
	{k = "lever", n = 11, at = {101, 109, 7}, id = 1945},
	{k = "lever", n = 12, at = {103, 109, 7}, id = 1945},
	{k = "lever", n = 13, at = {105, 109, 7}, id = 1945},
	{k = "wall", n = 14, tiles = {{107, 109, 7, 1050}}, levers = {13, 11, 12}, ordered = true, secs = 30}
}}}}
for _, m in ipairs(DATA.maps[1].mechs) do
	if m.id then put(m.id, Position(m.at[1], m.at[2], 7)) end
	if m.k == "wall" then for _, t in ipairs(m.tiles) do put(t[4], Position(t[1], t[2], 7)) end end
end
local real, given = dofile, nil
dofile = function(path) -- luacheck: ignore
	if path == "data/lib/chaos_map_mechs.lua" then
		if not given then error("no file") end
		return given
	end
	return real(path)
end
ChaosDepot = {onMoveItem = function() return RETURNVALUE_NOERROR end}
local X = dofile("data/scripts/chaos/map_mechs.lua")
local K, cfg = ChaosMapMechsCore, X.config
local U, S = cfg.aid.use, cfg.aid.step
local function use(p, x, y)
	local at = Position(x, y, 7)
	return actions[U].onUse(p, tiles[key(at)].items[1], at)
end
local function walk(p, x, y)
	p.pos = Position(x, y, 7)
	return steps[S].onStepIn(p, nil, p.pos)
end
local function last(p) return p.msgs[#p.msgs] end

-- ---------------------------------------------------------------- inert
local p = mkPlayer(101, 102)
globals.ChaosMapMechsStartup.onStartup()
eq(#timers, 0, "no data file: nothing at startup")
eq(use(p, 101, 101), false, "no data file: a lever is a stock lever")
given, MAP = DATA, "other"
globals.ChaosMapMechsStartup.onStartup()
eq(#timers, 0, "another map: nothing at startup")
check(walk(p, 101, 105) and p.hp == 1000, "another map: no trap")

-- ---------------------------------------------------------------- startup
MAP = "world"
globals.ChaosMapMechsStartup.onStartup()
fire(cfg.startDelayMs)
eq(tiles["101,101,7"].items[1].aid, U, "the lever has the action id")
eq(tiles["102,105,7"].ground.aid, S, "the trap's ground has the action id")
eq(tiles["105,101,7"].items[1].aid, 0, "a wall has none")
eq(ChaosDepot.onMoveItem(p, tiles["107,101,7"].items[1]), RETURNVALUE_NOTPOSSIBLE, "nobody pushes the chest away")
eq(ChaosDepot.onMoveItem(p, mkItem(1740)), RETURNVALUE_NOERROR, "any other chest moves as before")

-- ---------------------------------------------------------------- lever and wall
use(p, 101, 101)
eq(#tiles["105,101,7"].items + #tiles["105,102,7"].items, 0, "the wall is open")
eq(tiles["101,101,7"].items[1].id, 1946, "the lever is down")
eq(tiles["101,101,7"].items[1].aid, U, "and still works")
use(p, 101, 101)
eq(last(p), cfg.messages.already, "a second pull changes nothing")
p.pos = Position(105, 101, 7)
fire(60000)
eq(#tiles["105,101,7"].items, 1, "the wall closed")
check(p.pos.x ~= 105, "who stood in it is beside it")
eq(tiles["101,101,7"].items[1].id, 1945, "the lever is up again")
use(p, 101, 101)
eq(#tiles["105,101,7"].items, 0, "and opens it again")
fire(60000)

-- ---------------------------------------------------------------- three levers, an order
use(p, 105, 109)
eq(tiles["105,109,7"].items[1].id, 1946, "the first lever stays down")
use(p, 103, 109)
eq(last(p), cfg.messages.wrong, "the wrong second lever")
eq(tiles["105,109,7"].items[1].id, 1945, "puts the first one up")
use(p, 105, 109)
use(p, 101, 109)
eq(#tiles["107,109,7"].items, 1, "two of three: shut")
use(p, 101, 109)
eq(#tiles["107,109,7"].items, 1, "the same lever twice counts once")
use(p, 103, 109)
eq(#tiles["107,109,7"].items, 0, "the right order opens")
fire(30000)
for _, x in ipairs({101, 103, 105}) do eq(tiles[x .. ",109,7"].items[1].id, 1945, "lever up " .. x) end
eq(K.pull({}, {levers = {1, 2}}, 2), "wait", "with no order any lever counts")

-- ---------------------------------------------------------------- chest
p.level = 59
use(p, 107, 101)
eq(p.bank, 0, "under the chest's level")
p.level = 100
use(p, 107, 101)
check(p.bank == 500 and p.bag[2400] == 1 and p.bag[7618] == 5, "gold to the bank, items to the backpack")
eq(last(p), "You found: 500 gold, 1x thing 2400, 5x thing 7618.", "the text names the prize")
eq(p.store[7103500 + 3 * 12 + 2], 777, "the mark of the chest")
use(p, 107, 101)
check(p.bank == 500 and last(p) == cfg.messages.empty, "once a character")
local q = mkPlayer(107, 102)
q.full, q.store[7103500 + 3 * 12 + 2] = true, 555 -- a chest that had the place before
use(q, 107, 101)
check(q.bank == 500 and q.box[2400] == 1 and q.box[7618] == 5, "another chest's mark does not count; a full backpack: the inbox")
eq(last(q), cfg.messages.inbox, "and the player is told")
eq(K.storage(cfg, {map = {slot = 63}, i = 11}), 7104267, "the last key")
check(not K.storage(cfg, {map = {slot = 64}, i = 0}) and not K.storage(cfg, {map = {slot = 0}, i = 12}), "no key out of the block")

-- ---------------------------------------------------------------- doors
local r = mkPlayer(110, 106)
use(r, 110, 105)
eq(last(r), "It is locked. You need 1x thing 2089.", "no key")
r.bag[2089] = 1
use(r, 110, 105)
check(r.pos.y == 104 and r.bag[2089] == 0, "in, the key is used")
use(r, 110, 105)
check(r.pos.y == 106, "the way out is free")
tiles["110,104,7"].items[1] = mkItem(1050)
r.bag[2089] = 1
use(r, 110, 105)
check(r.pos.y == 106 and r.bag[2089] == 1, "a blocked door takes no key")
r.pos = Position(113, 106, 7)
use(r, 113, 105)
eq(last(r), cfg.messages.needChest, "the chest was not opened")
r.store[7103500 + 3 * 12 + 2] = 777
use(r, 113, 105)
eq(r.pos.y, 104, "the chest opens the door")
r.pos = Position(116, 106, 7)
use(r, 116, 105)
eq(r.pos.y, 106, "under the door's level")
r.level = 200
use(r, 116, 105)
eq(r.pos.y, 104, "at the door's level")
r.pos = Position(119, 106, 7)
use(r, 116, 105)
eq(r.pos.x, 119, "from far away nothing happens")

-- ---------------------------------------------------------------- passage
r.pos = Position(120, 102, 7)
fighting[r] = true
use(r, 120, 101)
eq(r.pos.x, 120, "not in a fight")
fighting[r] = nil
use(r, 120, 101)
check(r.pos.x == 125 and r.pos.y == 105, "to the other end")

-- ---------------------------------------------------------------- trap
walk(r, 101, 105)
check(r.hp == 800 and r.hurt == "fire", "a fifth of the full health")
walk(r, 102, 105)
eq(r.hp, 800, "once per `secs`, the whole trap")
for _ = 1, 40 do
	clock = clock + 3
	walk(r, 101, 105)
end
check(r.hp >= 1, "never kills")

-- ---------------------------------------------------------------- ambush
walk(r, 122, 107)
eq(table.concat(called, ","), "Rat,Rat,Wolf", "the monsters come")
clock = clock + 300
walk(r, 122, 107)
eq(#called, 3, "not again while one lives")
fire(cfg.ambush.life * 1000)
walk(r, 122, 107)
eq(#called, 6, "again when they are gone and the time passed")
fire(cfg.ambush.life * 1000)
walk(r, 122, 107)
eq(#called, 6, "gone, the time not passed")

-- O1168: the hunt's pace on every one of them, as on the same monster of the map
do
	local paced = 0
	ChaosPace = {apply = function(mon, include) paced = paced + (mon and include == true and 1 or 0) end}
	clock = clock + 300
	walk(r, 122, 107)
	eq(#called, 9, "they come again")
	eq(paced, 3, "each with the pace")
	ChaosPace = nil
end

-- ---------------------------------------------------------------- words, ids
local strings = real("data/scripts/chaos/i18n_strings.lua")
strings = type(strings) == "table" and strings or ChaosI18nStrings
for k, text in pairs(cfg.messages) do
	check(strings and strings["pt-BR"] and strings["pt-BR"][text], "pt-BR of " .. k)
end

print(string.format("map_mechs_test: %d checks, %d failures", count, failures))
os.exit(failures == 0 and 0 or 1)
