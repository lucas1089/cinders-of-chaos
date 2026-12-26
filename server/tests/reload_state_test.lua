-- Run from the server/ folder: luajit tests/reload_state_test.lua (and lua5.3; CI runs both)
-- O1168: what the worn gear and the passive tree gave a character survives /reload scripts. The equipment check is one timer
-- chain started at the server start; a reload loads item_mods.lua again and starts no second one.

local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then
		error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2)
	end
end

-- ---------------------------------------------------------------- engine mock
ITEM_ATTRIBUTE_DESCRIPTION, ITEM_ATTRIBUTE_NAME, ITEM_ATTRIBUTE_ATTACK_SPEED = 1, 2, 3
ITEM_ATTRIBUTE_ATTACK, ITEM_ATTRIBUTE_ARMOR, ITEM_ATTRIBUTE_DEFENSE = 11, 12, 13
CONST_SLOT_HEAD, CONST_SLOT_NECKLACE, CONST_SLOT_BACKPACK, CONST_SLOT_ARMOR, CONST_SLOT_RIGHT, CONST_SLOT_LEFT = 1, 2, 3, 4, 5, 6
CONST_SLOT_LEGS, CONST_SLOT_FEET, CONST_SLOT_RING, CONST_SLOT_AMMO = 7, 8, 9, 10
SLOTP_HEAD, SLOTP_NECKLACE, SLOTP_BACKPACK, SLOTP_ARMOR, SLOTP_RIGHT, SLOTP_LEFT = 1, 2, 4, 8, 16, 32
SLOTP_LEGS, SLOTP_FEET, SLOTP_RING, SLOTP_AMMO = 64, 128, 256, 512
WEAPON_NONE, WEAPON_SWORD, WEAPON_SHIELD, WEAPON_DISTANCE, WEAPON_WAND, WEAPON_AMMO = 0, 1, 4, 5, 6, 7
COMBAT_PHYSICALDAMAGE, COMBAT_FIREDAMAGE, COMBAT_HEALING, COMBAT_NONE = 1, 8, 128, 0
ORIGIN_NONE, ORIGIN_CONDITION, ORIGIN_SPELL, ORIGIN_MELEE, ORIGIN_RANGED, ORIGIN_WAND = 0, 1, 2, 3, 4, 5
CONDITION_ATTRIBUTES, CONDITIONID_DEFAULT, CONDITION_PARAM_SUBID = 1, 0, 2
CONDITION_PARAM_STAT_MAXHITPOINTS, CONDITION_PARAM_STAT_MAXMANAPOINTS = 10, 11
CONST_ME_BLOCKHIT, CONST_ME_NONE = 9, 0
RETURNVALUE_NOERROR = 0
SKILL_LEVEL = 8
CONTAINER_POSITION = 0xFFFF
Chaos = {}

local TYPES = {
	[2400] = {name = "magic sword", weaponType = WEAPON_SWORD, attack = 48, slot = 48},
	[2200] = {name = "wand of vortex", weaponType = WEAPON_WAND, attack = 0, slot = 48},
	[2456] = {name = "bow", weaponType = WEAPON_DISTANCE, attack = 0, slot = 48},
	[2466] = {name = "golden armor", armor = 14, slot = SLOTP_ARMOR},
	[2195] = {name = "boots of haste", armor = 1, slot = SLOTP_FEET},
	[2171] = {name = "platinum amulet", armor = 2, slot = SLOTP_NECKLACE},
	[2471] = {name = "golden helmet", armor = 12, slot = SLOTP_HEAD},
	[2495] = {name = "plate legs", armor = 8, slot = SLOTP_LEGS},
	[2514] = {name = "mastermind shield", weaponType = WEAPON_SHIELD, defense = 37, slot = 48},
	[2210] = {name = "gloves of the north", armor = 1, slot = 1024}
}
function ItemType(id)
	local t = TYPES[id] or {}
	return {
		getId = function() return id end,
		getName = function() return t.name or "" end,
		isContainer = function() return false end,
		isStackable = function() return false end,
		getWeaponType = function() return t.weaponType or 0 end,
		getSlotPosition = function() return t.slot or 0 end,
		getArmor = function() return t.armor or 0 end,
		getAttack = function() return t.attack or 0 end,
		getDefense = function() return t.defense or 0 end,
		getHitChance = function() return 0 end,
		getElementDamage = function() return 0 end,
		getAttackSpeed = function() return 0 end,
		getAbilities = function() return {} end
	}
end

local Item = {}
Item.__index = Item
local function newItem(id)
	return setmetatable({id = id, count = 1, attrs = {}, custom = {}}, Item)
end
function Item:getId() return self.id end
function Item:getType() return ItemType(self.id) end
function Item:getCount() return self.count end
function Item:getName() return ItemType(self.id):getName() end
function Item:getCustomAttribute(k) return self.custom[k:lower()] end
function Item:setCustomAttribute(k, v) self.custom[k:lower()] = v end
function Item:removeCustomAttribute(k) self.custom[k:lower()] = nil return true end
function Item:getAttribute(k) return self.attrs[k] or (k == ITEM_ATTRIBUTE_DESCRIPTION and "" or nil) end
function Item:setAttribute(k, v) self.attrs[k] = v end
function Item:removeAttribute(k) self.attrs[k] = nil end
function Item:getActionId() return 0 end
function Item:sendUpdate() end

local events, callbacks, timers = {}, {}, {}
local function registry(kind)
	return function(name)
		local obj = {name = name, kind = kind}
		obj.register = function(self) events[name] = self return true end
		obj.type = function() end
		return obj
	end
end
CreatureEvent = registry("creature")
GlobalEvent = registry("global")
EventCallback = setmetatable({}, {
	__newindex = function(self, k, v) rawset(self, "_pending", {k, v}) end,
	__index = function(self, k)
		if k == "register" then
			return function(this)
				local p = rawget(this, "_pending")
				callbacks[p[1]] = callbacks[p[1]] or {}
				table.insert(callbacks[p[1]], p[2])
				rawset(this, "_pending", nil)
			end
		end
	end
})
function addEvent(fn, ms, ...) timers[#timers + 1] = {fn = fn, ms = ms, args = {...}} end
local function runCheckCycle()
	timers = {}
	events.ChaosItemModsStartup.onStartup()
	local steps = 0
	while steps < 12 do
		local t
		for i, timer in ipairs(timers) do
			if timer.ms == 250 then t = table.remove(timers, i) break end
		end
		if not t then break end
		steps = steps + 1
		t.fn((table.unpack or unpack)(t.args))
	end
end
function doTargetCombatHealth() end

-- creatures: a player with a health, a mana and a vocation, and a bag of conditions
local Creature = {}
Creature.__index = Creature
local nextId = 1
local function newCreature(kind, t)
	t = t or {}
	nextId = nextId + 1
	return setmetatable({cid = 0x10000000 + nextId, kind = kind, slots = {}, speed = 0, baseSpeed = 400, health = t.health or 1000,
		maxHealth = t.maxHealth or 100000, mana = t.mana or 0, maxMana = t.maxMana or 100000, registered = {}, conds = {}, condCalls = 0,
		tier = "normal"}, Creature)
end
function Creature:getId() return self.cid end
function Creature:isPlayer() return self.kind == "player" end
function Creature:isMonster() return self.kind == "monster" end
function Creature:getMaster() return nil end
function Creature:getSlotItem(slot) return self.slots[slot] end
function Creature:getBaseSpeed() return self.baseSpeed end
function Creature:changeSpeed(d) self.speed = self.speed + d end
function Creature:getHealth() return self.health end
function Creature:getMaxHealth() return self.maxHealth end
function Creature:getMana() return self.mana end
function Creature:getMaxMana() return self.maxMana end
function Creature:addHealth(a, b) if type(a) == "string" then self.health = math.min(self.maxHealth, self.health + b) end end
function Creature:addMana(v) self.mana = math.min(self.maxMana, self.mana + v) end
function Creature:registerEvent(name) self.registered[name] = true end
function Creature:getPosition() return {x = 100, y = 100, z = 7, sendMagicEffect = function() end} end
function Creature:getType() return {isBoss = function() return false end, getElementList = function() return {} end} end
function Creature:getName() return "orc" end
function Creature:getVocation()
	return {getManaGainAmount = function() return 5 end, getManaGainTicks = function() return 3000 end}
end
function Creature:removeCondition(kind, id, sub) self.conds[sub] = nil end
function Creature:addCondition(c) self.condCalls = self.condCalls + 1; self.conds[c.params[CONDITION_PARAM_SUBID]] = c end
function Condition(kind)
	local c = {kind = kind, params = {}}
	function c:setTicks() end
	function c:setParameter(k, v) self.params[k] = v end
	return c
end
function ChaosTierOf(c) return c.tier end
local online = {}
Game = {getPlayers = function() return online end, createItem = function(id) return newItem(id) end}

local FILE = "data/scripts/chaos/item_mods.lua"
dofile(FILE)
local M = ChaosItemMods
events.ChaosItemModsStartup.onStartup() -- the server start; never again below
local function seconds3() -- 3 s of the chain: 12 slices, every player checked once
	for _ = 1, 12 do
		local t
		for i, timer in ipairs(timers) do
			if timer.ms == 250 then t = table.remove(timers, i) break end
		end
		t.fn((table.unpack or unpack)(t.args))
	end
end
local function worn(id, mods)
	local it = newItem(id)
	it.custom["rarity"] = 5
	for k, v in pairs(mods) do it:setCustomAttribute(M.attr(k), v) end
	return it
end
local function login(p)
	online[#online + 1] = p
	for _, e in pairs(events) do if e.onLogin then e.onLogin(p) end end
end
local function life(p) local c = p.conds[7222]; return c and c.params[CONDITION_PARAM_STAT_MAXHITPOINTS] or 0 end

local a = newCreature("player")
a.slots[CONST_SLOT_FEET] = worn(2195, {movespeed = 10})
login(a); seconds3()
eq(a.speed, 40, "10% of 400")
dofile(FILE) -- /reload scripts
seconds3()
eq(a.speed, 40, "the boots count once after a reload")
a.slots[CONST_SLOT_FEET] = nil; seconds3()
eq(a.speed, 0, "nothing left with the boots off")

local b = newCreature("player")
b.slots[CONST_SLOT_ARMOR] = worn(2466, {maxlife = 500, manaregen = 50})
login(b)
eq(life(b), 500, "a login after the reload")
b.mana = 0; seconds3()
eq(b.mana > 0, true, "mana regenerates")
b.slots[CONST_SLOT_ARMOR] = nil; seconds3(); seconds3()
eq(life(b), 0, "the armor off")
local c = newCreature("player"); login(c)
c.slots[CONST_SLOT_ARMOR] = worn(2466, {maxlife = 500}); seconds3(); seconds3()
eq(life(c), 500, "a piece put on later")

-- ---------------------------------------------------------------- the tree's speed: one listener, one state
do
	local n = 1000
	setmetatable(_G, {__index = function(t, k)
		if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
	end})
	Chaos = {storage = {}, tables = {}, passive = {}}
	ChaosOpcodes, ChaosItemModsCache = {}, {}
	local p, speed, store = {}, 0, {}
	function p:getId() return 7 end
	function p:removeCondition() end
	function p:addCondition() end
	function p:setStorageValue(k, v) store[k] = v end
	function p:getStorageValue(k) return store[k] or 0 end
	function p:getCharacterStat() return 0 end
	function p:setCharacterStat() end
	function p:changeSpeed(d) speed = speed + d end
	function p:isPlayer() return true end
	function p:getMaxHealth() return 1000 end
	local TREE = "data/scripts/chaos/passivetree_effects.lua"
	for load = 1, 3 do
		dofile(TREE)
		for _, fn in ipairs(ChaosPassiveTree.listeners) do fn(p, {speed = 400}) end
		eq(speed, 40, "the tree's speed after load " .. load)
	end
	eq(#ChaosPassiveTree.listeners, 1, "one listener")
end

print(string.format("reload_state_test: %d checks OK", checks))
