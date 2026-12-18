-- Run from the server/ folder: luajit tests/pz_guard_test.lua (or lua5.3; CI runs both)
-- PZ guard (data/scripts/chaos/pz_guard_core.lua): scripted damage never lands on a player in a protection zone.
-- Unit checks of the guard, its install through chaos_constants.lua, and static checks over every Chaos script:
-- a script that keeps doTargetCombat / doTargetCombatHealth in a local at load time loads chaos_constants.lua (and so
-- the guard) first, and direct health removal (addHealth with a negative amount) is only in the reviewed places.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("pz_guard_test", "find")
local failures, count = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end

-- ================================================================== a mocked engine
TILESTATE_PROTECTIONZONE = 1
COMBAT_HEALING = 128
COMBAT_EARTHDAMAGE = 2
COMBAT_MANADRAIN = 64
PlayerFlag_IgnoreProtectionZone = 4096
local pz = {}
local function key(p) return p.x .. "," .. p.y .. "," .. p.z end
local Tl = {}
Tl.__index = Tl
function Tl:hasFlag(f) return f == TILESTATE_PROTECTIONZONE and pz[key(self.p)] == true end
function Tile(p) return setmetatable({p = p}, Tl) end
local creatures = {}
local Cr = {}
Cr.__index = Cr
function Cr:getId() return self.id end
function Cr:isPlayer() return self.player == true end
function Cr:getPosition() return self.pos end
function Cr:hasFlag(f) return self.flags ~= nil and self.flags[f] == true end
local function make(id, o)
	o.id = id
	creatures[id] = setmetatable(o, Cr)
	return creatures[id]
end
function Creature(id) return creatures[id] end

local landed = {}
local function rawHit(caster, target, ctype, min, max)
	landed[#landed + 1] = {caster = caster, target = target, min = min}
	return true
end
doTargetCombat = rawHit
doTargetCombatHealth = rawHit

local carpet = {x = 31648, y = 32256, z = 6}
local cell = {x = 31648, y = 32253, z = 6}
pz[key(carpet)] = true
local wyrm = make(0x40000001, {pos = cell})
local lowbie = make(0x10000001, {player = true, pos = carpet})
local hunter = make(0x10000002, {player = true, pos = cell})
local gm = make(0x10000003, {player = true, pos = carpet, flags = {[PlayerFlag_IgnoreProtectionZone] = true}})

-- ================================================================== the core
dofile("data/scripts/chaos/pz_guard_core.lua")
local Z = ChaosPzGuard
check(Z.inPz(lowbie) and not Z.inPz(hunter), "inPz reads the tile flag")
check(Z.inPz(lowbie.id), "inPz takes a creature id")
check(not Z.inPz(nil) and not Z.inPz(0), "no creature: not in PZ")
check(Z.blocks(wyrm, lowbie, COMBAT_EARTHDAMAGE, -58, -58), "a monster's scripted hit on a player in PZ is dropped")
check(Z.blocks(wyrm.id, lowbie.id, COMBAT_EARTHDAMAGE, -58, -58), "ids work as well as creatures")
check(Z.blocks(0, lowbie, COMBAT_EARTHDAMAGE, -58, -58), "a hit with no caster is dropped too")
check(Z.blocks(hunter, lowbie, COMBAT_EARTHDAMAGE, -10, -10), "another player's scripted hit is dropped")
check(Z.blocks(wyrm, lowbie, COMBAT_MANADRAIN, -10, -10), "a mana drain is dropped")
check(not Z.blocks(wyrm, hunter, COMBAT_EARTHDAMAGE, -58, -58), "off the PZ it lands")
check(not Z.blocks(hunter, wyrm, COMBAT_EARTHDAMAGE, -58, -58), "a monster target is never guarded")
check(not Z.blocks(lowbie, lowbie, COMBAT_HEALING, 50, 50), "healing passes")
check(not Z.blocks(wyrm, lowbie, COMBAT_MANADRAIN, 30, 30), "mana gain passes")
check(not Z.blocks(lowbie, lowbie, COMBAT_EARTHDAMAGE, -5, -5), "a self cost passes")
check(not Z.blocks(gm, lowbie, COMBAT_EARTHDAMAGE, -5, -5), "staff with IgnoreProtectionZone pass")

-- ================================================================== the install (through chaos_constants.lua)
Chaos = nil
dofile("data/scripts/chaos/chaos_constants.lua")
check(doTargetCombat ~= rawHit and doTargetCombatHealth ~= rawHit, "chaos_constants installs the guard")
local wrapped = doTargetCombat
dofile("data/scripts/chaos/chaos_constants.lua")
check(doTargetCombat == wrapped, "a second load keeps the same wrapper")
landed = {}
check(doTargetCombat(wyrm.id, lowbie, COMBAT_EARTHDAMAGE, -58, -58) == false, "doTargetCombat drops the PZ hit")
check(#landed == 0, "nothing reached the engine")
doTargetCombatHealth(wyrm.id, hunter, COMBAT_EARTHDAMAGE, -58, -58, 0)
check(#landed == 1 and landed[1].min == -58, "a hit off the PZ reaches the engine with its arguments")
-- a later wrapper (combatlog.lua keeps the guarded function as its raw one) still drops PZ hits
local outer = doTargetCombat
doTargetCombat = function(...) return outer(...) end
landed = {}
doTargetCombat(wyrm.id, lowbie, COMBAT_EARTHDAMAGE, -58, -58)
check(#landed == 0, "a wrapper over the guard still drops PZ hits")
doTargetCombat = outer

-- ================================================================== O821: a timer that fires after its creature is gone
-- the walking run of 2026-11-30: "luaDoTargetCombat(). Creature not found" 38 times, in timer events (a damage over
-- time tick, a delayed strike: the id kept in addEvent named a creature that died or logged out)
check(Z.gone(nil, false) and Z.gone(nil, true), "nil is gone (a Creature(cid) lookup that found nothing)")
check(not Z.gone(0, true), "the caster 0 is the engine's no caster")
check(Z.gone(0, false), "a target 0 is no creature")
check(Z.gone(0x40009999, false) and Z.gone(0x40009999, true), "an id that names no creature any more")
check(not Z.gone(wyrm.id, false) and not Z.gone(wyrm, true), "a live id or a userdata passes")
local before = Z.goneDropped or 0
landed = {}
local tick = function(cid, targetId) return doTargetCombat(cid, targetId, COMBAT_EARTHDAMAGE, -20, -20, 0) end
check(tick(wyrm.id, 0x10009999) == false, "a tick on a target that logged out returns false")
check(tick(0x40009999, hunter.id) == false, "a tick of a caster that died returns false")
check(tick(Creature(0x40009999), hunter.id) == false, "a nil caster (the lookup of a dead one) returns false")
check(#landed == 0, "none of them reached the engine (no 'Creature not found' line)")
check((Z.goneDropped or 0) - before == 3, "counted: " .. tostring((Z.goneDropped or 0) - before))
check(tick(0, hunter.id) == true and #landed == 1, "a casterless hit on a live target lands")
check(tick(wyrm.id, hunter.id) == true and #landed == 2, "a live caster on a live target lands")
local savedCreature = Creature
Creature = nil
check(not Z.gone(0x40009999, false), "no lookup to ask (a bare test engine): passes as before")
Creature = savedCreature

-- ================================================================== static checks over every Chaos script
local function listLua(dir)
	local out = {}
	local ok, p = pcall(io.popen, 'find "' .. dir .. '" -name "*.lua"')
	if ok and p then
		for line in p:lines() do
			out[#out + 1] = line
		end
		p:close()
	end
	table.sort(out)
	return out
end
local function read(path)
	local f = io.open(path, "r")
	if not f then
		return nil
	end
	local s = f:read("*a")
	f:close()
	return s
end

local files = listLua("data/scripts/chaos")
check(#files > 100, "the Chaos scripts are listed (" .. #files .. ")")
-- direct health removal reviewed against the PZ (path suffix -> why it cannot reach a player in PZ)
local addHealthOk = {
	["/raid.lua"] = "hurt(): raid monsters and bosses only",
	["/descent.lua"] = "hurt(): monsters, and the shrine's self cost the player chose (never lethal)",
	["/trials.lua"] = "the trial boss's own health",
	["/invasion.lua"] = "clashHit(): one invader hits another (Monster() of a listed invader, O410), never a player"
}
for _, path in ipairs(files) do
	local src = read(path) or ""
	local code = src:gsub("%-%-[^\n]*", "") -- comments out
	-- a load-time copy of the combat functions comes after chaos_constants.lua (the guard) is loaded
	local at = nil
	for pos, nextChar in code:gmatch("()=%s*doTargetCombat%a*%s*(%S)") do
		if nextChar ~= "(" and not at then
			at = pos -- a copy (`local hit = doTargetCombat or ...`), not a call
		end
	end
	if at and not path:find("pz_guard_core%.lua$") and not path:find("chaos_constants%.lua$") then
		local loads = code:find('chaos_constants%.lua"%)')
		check(loads ~= nil and loads < at, path .. " copies doTargetCombat after loading chaos_constants.lua")
	end
	-- no script reaches past the guard to the raw engine function
	if not path:find("pz_guard_core%.lua$") then
		check(not code:find("ChaosPzGuard%.raw"), path .. " does not use the unguarded combat functions")
	end
	if code:find("addHealth%(%s*%-") or code:find("addHealth%(%s*\"%a+\"%s*,%s*%-") then
		local ok = false
		for suffix in pairs(addHealthOk) do
			ok = ok or path:sub(-#suffix) == suffix
		end
		check(ok, path .. " removes health directly: guard it with a PZ check and list it in pz_guard_test.lua")
	end
end
local consts = read("data/scripts/chaos/chaos_constants.lua") or ""
check(consts:find("ChaosPzGuard%.install%(%)") ~= nil, "chaos_constants.lua installs the guard")

-- ================================================================== O986: PvP by choice blocks scripted PvP hits outside PZ
do
	local victim = make(0x10000004, {player = true, pos = cell})
	local summon = make(0x40000002, {pos = cell, master = hunter})
	local origOptIn = _G.ChaosPvpOptIn
	local origNoErr = _G.RETURNVALUE_NOERROR
	_G.RETURNVALUE_NOERROR = 0
	local blocked = true
	_G.ChaosPvpOptIn = {
		enabled = function() return true end,
		guard = function(c, t)
			if c == wyrm then return 0 end
			return blocked and 55 or 0
		end
	}
	landed = {}
	check(doTargetCombatHealth(hunter.id, victim.id, COMBAT_EARTHDAMAGE, -40, -40, 0) == false, "PvP opt-in drops scripted player->player hit outside PZ")
	check(doTargetCombatHealth(summon.id, victim.id, COMBAT_EARTHDAMAGE, -40, -40, 0) == false, "PvP opt-in drops scripted summon->player hit outside PZ")
	check(#landed == 0, "blocked PvP opt-in hits never reach engine")
	check(doTargetCombatHealth(wyrm.id, victim.id, COMBAT_EARTHDAMAGE, -40, -40, 0) == true and #landed == 1, "monster->player hit outside PZ still lands")
	check(doTargetCombatHealth(hunter.id, victim.id, COMBAT_HEALING, 40, 40, 0) == true and #landed == 2, "player->player healing still lands")
	check(doTargetCombatHealth(hunter.id, hunter.id, COMBAT_EARTHDAMAGE, -10, -10, 0) == true and #landed == 3, "self cost still lands")
	blocked = false
	check(doTargetCombatHealth(hunter.id, victim.id, COMBAT_EARTHDAMAGE, -40, -40, 0) == true and #landed == 4, "when both players opt in, scripted PvP hit lands")
	_G.ChaosPvpOptIn = origOptIn
	_G.RETURNVALUE_NOERROR = origNoErr
end

print(string.format("pz_guard_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
