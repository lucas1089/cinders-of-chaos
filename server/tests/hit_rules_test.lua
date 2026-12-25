-- Run from the server/ folder: luajit tests/hit_rules_test.lua (and lua5.3; CI runs both)
-- Hits the engine gives no damage event (ORIGIN_NONE: the Bloodrage cleave, the axe cleave, the Samurai's counter): they
-- still ask what the monster's own events would let through (hit_rules_core.lua). With the real boss_mechanics.lua,
-- berserker_combat.lua, weapon_families.lua and thief_combat.lua on a mocked engine: a boss that is immune while its
-- adds live loses nothing to a cleave on an add beside it, a shielded one takes its share, a free one takes it all.
-- The rules of the raid boss and the Nemesis: raid_test.lua, nemesis_test.lua.
local checks, fails = 0, 0
local function eq(a, b, what)
	checks = checks + 1
	if a ~= b then
		fails = fails + 1
		print("FAIL " .. what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
	end
end

-- ------------------------------------------------------------------ the engine
local n = 1000
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z][A-Z0-9_]+$") then n = n + 1 rawset(t, k, n) return n end
end})
COMBAT_NONE, COMBAT_PHYSICALDAMAGE, COMBAT_FIREDAMAGE, COMBAT_MANADRAIN, COMBAT_HEALING = 0, 1, 8, 64, 128
ORIGIN_NONE, ORIGIN_CONDITION, ORIGIN_SPELL, ORIGIN_MELEE, ORIGIN_RANGED = 0, 1, 2, 3, 4
RETURNVALUE_NOERROR = 0
local events, timers, creatures = {}, {}, {}
local function eventMock(name)
	local e = setmetatable({name = name}, {__index = function() return function() return true end end})
	e.register = function() if name then events[name] = e end return true end
	return e
end
CreatureEvent, GlobalEvent, TalkAction, Action, MoveEvent = eventMock, eventMock, eventMock, eventMock, eventMock
EventCallback = setmetatable({}, {__index = function() return function() end end, __newindex = function() end})
local clock = 1000000
os.mtime = function() return clock end
function addEvent(fn, _, ...) timers[#timers + 1] = {fn, {...}} return #timers end
function stopEvent() end
local function flush()
	local list = timers
	timers = {}
	for _, t in ipairs(list) do t[1]((table.unpack or unpack)(t[2])) end
end
db = {storeQuery = function() return false end, query = function() return true end, asyncQuery = function() return true end,
	escapeString = function(s) return "'" .. s .. "'" end}
result = {free = function() end}
json = {encode = function() return "{}" end, decode = function() return {} end}
configManager = {getNumber = function() return 0 end, getBoolean = function() return false end}
local spectators = {}
Game = setmetatable({getPlayers = function() return {} end, getSpectators = function() return spectators end},
	{__index = function() return function() return nil end end})
function Position(x, y, z)
	return {x = x, y = y, z = z, sendMagicEffect = function() end, sendDistanceEffect = function() end, getDistance = function() return 1 end}
end
function Tile() return nil end
function Creature(id) return creatures[id] end
Player, Monster = Creature, Creature
local empty = setmetatable({}, {__index = function() return function() return 0 end end})
function ItemType() return empty end
function MonsterType() return nil end
function Condition() return setmetatable({}, {__index = function() return function() return true end end}) end
ChaosSpell = {canAttack = function() return true end}
local function new(o)
	n = n + 1
	local c = {id = n, health = o.health, max = o.health}
	setmetatable(c, {__index = function() return function() return nil end end})
	c.getId = function() return c.id end
	c.isPlayer = function() return o.voc ~= nil end
	c.isMonster = function() return o.voc == nil end
	c.getPlayer = function() return o.voc and c or nil end
	c.getHealth = function() return c.health end
	c.getMaxHealth = function() return c.max end
	c.getLevel = function() return 300 end
	c.getName = function() return o.name or "x" end
	c.getGuid = function() return c.id end
	c.getPosition = function() return Position(100, 100, 7) end
	c.hasCondition = function() return false end
	c.getStorageValue = function() return -1 end
	c.getVocation = function() return setmetatable({getId = function() return o.voc end}, {__index = empty}) end
	c.getCondition = function(_, _, _, sub) return o.sub ~= nil and sub == o.sub and {getTicks = function() return 1000 end} or nil end
	creatures[c.id] = c
	return c
end
-- Game::combatChangeHealth: an ORIGIN_NONE hit runs no event of the target
local seen = {"ChaosBerserkerCombat", "ChaosThiefCombat", "ChaosBossMechHealth"}
local function deal(attacker, target, ctype, amount, _, _, origin)
	attacker = type(attacker) == "number" and creatures[attacker] or attacker
	target = type(target) == "number" and creatures[target] or target
	local p, s = math.abs(amount), 0
	if origin ~= ORIGIN_NONE then
		for _, name in ipairs(seen) do
			p, _, s = events[name].onHealthChange(target, attacker, p, ctype, s, ctype, origin)
			p, s = -math.abs(p), -math.abs(s)
		end
	end
	target.health = target.health - math.abs(p) - math.abs(s)
	return true
end
doTargetCombat, doTargetCombatHealth = deal, deal

dofile("data/scripts/chaos/chaos_constants.lua")
Chaos.sendChunked = function() return true end
dofile("data/scripts/chaos/boss_mechanics.lua")
dofile("data/scripts/chaos/berserker_combat.lua")
dofile("data/scripts/chaos/weapon_families.lua")
dofile("data/scripts/chaos/thief_combat.lua")

-- ------------------------------------------------------------------ the bosses' adds phases
local IDS, SUB = Chaos.classes.ids, Chaos.classes.subId
local SHIELD = 0.4
local function scene(mode, voc, sub)
	local p = new({voc = voc, sub = sub, health = 5000})
	local boss, ward = new({health = 1000000, name = "Boss"}), new({health = 400000, name = "Ward"})
	local profile = {label = "Boss", adds = {{mode = "immune"}, {mode = "shield", reduce = SHIELD}, {mode = "empower", mult = 1.5}}}
	ChaosBossMech.fights[boss.id] = {id = boss.id, profile = profile, adds = {[ward.id] = true},
		st = {addsPhase = ({immune = 1, shield = 2, empower = 3})[mode], p = profile, stacks = {}, t0 = clock}}
	spectators = {p, boss, ward}
	return p, boss, ward
end
local function lost(c) return c.max - c.health end
local weapon = setmetatable({getAttackSpeed = function() return 0 end}, {__index = empty})
local hits = {
	["the Bloodrage cleave"] = function(mode)
		local p, boss, ward = scene(mode, IDS.berserker, SUB.bloodrage)
		deal(p, ward, COMBAT_PHYSICALDAMAGE, 2000, nil, nil, ORIGIN_MELEE)
		flush()
		return boss, ward
	end,
	["the axe cleave"] = function(mode)
		local p, boss, ward = scene(mode, IDS.warrior)
		ChaosWeaponFamiliesGlue.hit(p, ward, weapon, weapon, "axe", -20000, 0, COMBAT_PHYSICALDAMAGE)
		flush()
		return boss, ward
	end,
	["the Counter Stance strike"] = function(mode)
		local p, boss, ward = scene(mode, IDS.samurai, SUB.counter)
		deal(boss, p, COMBAT_PHYSICALDAMAGE, 1000, nil, nil, ORIGIN_MELEE)
		flush()
		return boss, ward
	end,
}
for name, strike in pairs(hits) do
	clock = clock + 5000
	local full = lost((strike("empower")))
	eq(full > 0, true, name .. ": a boss that can be hurt loses health (" .. full .. ")")
	clock = clock + 5000
	eq(lost((strike("immune"))), 0, name .. ": nothing to a boss immune while its adds live")
	clock = clock + 5000
	eq(lost((strike("shield"))), math.floor(full * (1 - SHIELD)), name .. ": the share a shielded boss takes")
	-- the adds are gone: the phase ends with them
	clock = clock + 5000
	local boss, ward = strike("immune")
	creatures[ward.id] = nil
	eq(ChaosHitRules.taken(boss, nil, 1000), 1000, name .. ": no adds left: all of it")
end

-- ------------------------------------------------------------------ the core
local R = ChaosHitRules
local saved = R.rules
R.rules = {}
local target, attacker = {}, {}
eq(R.taken(target, attacker, 100), 100, "no rule: the hit as it is")
R.rule("half", function(t, a) return t == target and a == attacker and 0.5 or nil end)
eq(R.taken(target, attacker, 101), 50, "a rule's share, rounded down")
eq(R.taken({}, attacker, 101), 101, "nil: the rule has no say")
R.rule("fifth", function() return 0.2 end)
eq(R.taken(target, attacker, 100), 10, "the shares of all rules")
R.rule("half", function() return 0 end)
eq(R.taken(target, attacker, 100), 0, "a rule set again replaces itself; 0: not hurt at all")
R.rules = {}
R.rule("broken", function() error("no such creature") end)
eq(R.taken(target, attacker, 100), 100, "a rule that fails is skipped")
eq(R.lastError and R.lastError:find("broken", 1, true) ~= nil, true, "and named")
R.rules = saved

print(string.format("hit_rules_test: %d checks, %d failures", checks, fails))
os.exit(fails == 0 and 0 or 1)
