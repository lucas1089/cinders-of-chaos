-- Run from the server/ folder: luajit tests/loadtest_hunt_test.lua (CI runs it with LuaJIT and Lua 5.3)
-- The TEST ONLY hunt script of the load test (tools/loadtest_hunt.lua) on a fake engine: a bot gets the hand weapons of
-- its class's starter kit at login (newplayer_config.lua, every class of docs/BETA_READINESS.md B5), its mana back at
-- its check, turns to its target, is kept alive, and the minute line counts armed bots, turns and mana given back.
dofile("data/scripts/chaos/chaos_constants.lua")

local fails, checks = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what)
	ok(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

-- ------------------------------------------------------------------ fake engine
CONST_SLOT_LEFT, CONST_SLOT_RIGHT = 6, 5
DIRECTION_NORTH, DIRECTION_EAST, DIRECTION_SOUTH, DIRECTION_WEST = 0, 1, 2, 3

local events, timers, printed = {}, {}, {}
local function event(name)
	local e = {name = name}
	function e:register()
		events[name] = self
	end
	return e
end
CreatureEvent, GlobalEvent = event, event
function addEvent(fn, ms)
	timers[#timers + 1] = {fn = fn, ms = ms}
end
local realPrint = print
print = function(s)
	printed[#printed + 1] = s
end
local clock = 1000000
os.time = function()
	return clock
end

local creatures = {}
function Player(id)
	local c = creatures[id]
	return c and c.player and c or nil
end

local function monster(id, x, y)
	local m = {id = id, pos = {x = x, y = y, z = 7}, health = 100}
	function m:isMonster() return true end
	function m:getMaster() return nil end
	function m:getHealth() return self.health end
	function m:getPosition() return self.pos end
	creatures[id] = m
	return m
end

local function bot(id, name, voc, level)
	local p = {id = id, player = true, name = name, voc = voc, level = level, pos = {x = 100, y = 100, z = 7},
		health = 1000, maxHealth = 1000, mana = 500, maxMana = 500, dir = DIRECTION_SOUTH, slots = {}, added = {},
		registered = {}}
	function p:getName() return self.name end
	function p:getId() return self.id end
	function p:getVocation()
		local v = self.voc
		return {getId = function() return v end}
	end
	function p:getLevel() return self.level end
	function p:getPosition() return self.pos end
	function p:getHealth() return self.health end
	function p:getMaxHealth() return self.maxHealth end
	function p:setHealth(h) self.health = h end
	function p:getMana() return self.mana end
	function p:getMaxMana() return self.maxMana end
	function p:addMana(n) self.mana = self.mana + n end
	function p:getTarget() return self.target end
	function p:setTarget(t) self.target = t end
	function p:getDirection() return self.dir end
	function p:setDirection(d) self.dir = d end
	function p:getSlotItem(slot) return self.slots[slot] end
	function p:addItem(itemId, count, canDrop, subType, slot)
		self.added[#self.added + 1] = {id = itemId, slot = slot}
		self.slots[slot] = {id = itemId}
		return self.slots[slot]
	end
	function p:registerEvent(n) self.registered[n] = true end
	creatures[id] = p
	return p
end

local spectators = {}
Game = {getSpectators = function(pos) return spectators end}

dofile("tools/loadtest_hunt.lua")
print = realPrint
eq(ChaosNewPlayer, nil, "no starter kits loaded before a login")
ok(events.LoadTestHuntLogin and events.LoadTestHuntNoDeath and events.ChaosLoadTestHunt, "three events registered")

-- ------------------------------------------------------------------ the class weapon at login
local ids = Chaos.classes.ids
-- the classes of the B5 plan (--classes), each at the lowest level band
local plan = {"elementalist", "berserker", "mystic", "beastmaster", "inquisitor", "bonelord", "lich", "illusionist",
	"warrior", "deadeye", "thief", "monk", "samurai"}
local nextId = 0x10000000
for _, cls in ipairs(plan) do
	nextId = nextId + 4
	local p = bot(nextId, "Loadbot " .. cls, ids[cls], 100)
	events.LoadTestHuntLogin.onLogin(p)
	local NP = ChaosNewPlayer
	ok(NP and NP.kitFor, cls .. ": the script loads the starter kits when newplayer.lua did not")
	ok(p.registered.LoadTestHuntNoDeath, cls .. ": kept alive")
	ok(p.slots[CONST_SLOT_LEFT] or p.slots[CONST_SLOT_RIGHT], cls .. ": a weapon in a hand")
	-- what was put on is the kit's hand weapon of that level
	local kit = ChaosNewPlayer.kitFor(ids[cls])
	for _, e in ipairs(kit.equip) do
		local slot = (e.slot == "left" and CONST_SLOT_LEFT) or (e.slot == "right" and CONST_SLOT_RIGHT)
		if slot and e.id then
			eq(p.slots[slot] and p.slots[slot].id, (ChaosNewPlayer.equipFor(e, 100)), cls .. ": kit item in the " .. e.slot .. " hand")
		end
	end
end
do
	-- the Berserker: the two-handed battle axe, nothing in the shield hand
	local p = bot(0x20000000, "Loadbot Axe", ids.berserker, 300)
	events.LoadTestHuntLogin.onLogin(p)
	eq(p.slots[CONST_SLOT_LEFT] and p.slots[CONST_SLOT_LEFT].id, 2378, "berserker: battle axe")
	eq(p.slots[CONST_SLOT_RIGHT], nil, "berserker: no shield")
	-- a hand that holds something keeps it, and a second login adds nothing
	local q = bot(0x20000004, "Loadbot Keep", ids.warrior, 100)
	q.slots[CONST_SLOT_LEFT] = {id = 1}
	events.LoadTestHuntLogin.onLogin(q)
	eq(q.slots[CONST_SLOT_LEFT].id, 1, "a full hand is kept")
	local n = #q.added
	events.LoadTestHuntLogin.onLogin(q)
	eq(#q.added, n, "a second login adds nothing")
	-- a player that is no bot gets nothing
	local r = bot(0x20000008, "Someone", ids.warrior, 100)
	events.LoadTestHuntLogin.onLogin(r)
	eq(#r.added, 0, "no weapon for a player")
	ok(not r.registered.LoadTestHuntNoDeath, "a player can die")
	creatures[0x20000008] = nil
end

-- ------------------------------------------------------------------ the checks: health, mana, target, facing
printed = {}
print = function(s)
	printed[#printed + 1] = s
end
events.ChaosLoadTestHunt.onStartup()
local step = timers[#timers].fn
eq(timers[#timers].ms, 500, "a group every 500 ms")

local caster = bot(0x30000000, "Loadbot Caster", ids.elementalist, 300) -- id % 4 == 0: the first group
events.LoadTestHuntLogin.onLogin(caster)
caster.mana, caster.health = 120, 400
local rat = monster(0x40000000, 103, 101) -- east, farther along x
spectators = {rat}
-- one full round of the four groups
for _ = 1, 4 do
	step()
end
eq(caster.mana, 500, "mana back to full")
eq(caster.health, 1000, "health below half back to full")
eq(caster.target, rat, "the nearest monster is the target")
eq(caster.dir, DIRECTION_EAST, "faces the target")
-- the target moves north of the bot
rat.pos = {x = 101, y = 96, z = 7}
for _ = 1, 4 do
	step()
end
eq(caster.dir, DIRECTION_NORTH, "turns with the target")
caster.mana = 300
-- the minute line after 60 s
clock = clock + 60
for _ = 1, 4 do
	step()
end
print = realPrint
local line = printed[#printed] or ""
ok(line:find("^%[loadtest%-hunt%] t=%d+ bots=%d+ fighting=%d+ armed=%d+ faced=%d+ mana_used=%d+$") ~= nil, "minute line: " .. line)
local bots = tonumber(line:match("bots=(%d+)"))
eq(tonumber(line:match("armed=(%d+)")), bots, "every bot armed")
-- every bot stands at the same spot and targets the same rat: two turns each (east, then north)
eq(tonumber(line:match("faced=(%d+)")), 2 * bots, "two turns a bot counted")
-- 500 - 120 at the first round, 500 - 300 at the last; the other bots were full
eq(tonumber(line:match("mana_used=(%d+)")), 380 + 200, "mana given back counted")
-- the line before it: turns and mana of each bot (tools/ci/loadtest_live.py counts the active bots of each level with it)
local each = printed[#printed - 1] or ""
ok(each:find("^%[loadtest%-hunt%-bots%] t=%d+ ") ~= nil, "bots line: " .. each)
local listed = 0
for _ in each:gmatch(" %S+=%d+/%d+") do
	listed = listed + 1
end
eq(listed, bots, "every bot in the line")
ok(each:find(" Caster=2/580", 1, true) ~= nil, "the caster's turns and mana: " .. each)
ok(each:find(" monk=2/0", 1, true) ~= nil, "a bot that spent nothing: " .. each)
-- the next minute counts from zero
print = function(s)
	printed[#printed + 1] = s
end
clock = clock + 60
for _ = 1, 4 do
	step()
end
print = realPrint
ok((printed[#printed - 1] or ""):find(" Caster=0/0", 1, true) ~= nil, "a new minute: " .. tostring(printed[#printed - 1]))
ok(not events.LoadTestHuntNoDeath.onPrepareDeath(caster, nil), "a death is refused")

print(string.format("loadtest_hunt_test: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
