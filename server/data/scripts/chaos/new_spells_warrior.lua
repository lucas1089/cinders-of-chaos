-- new_spells_warrior.lua: the engine side of the buffs of the Warrior line's new spells (O982 lot 1, docs/NOVAS_MAGIAS.md 8).
-- The spells run in the spells Lua state and leave a timer condition (CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, sub id
-- ChaosNewSpells.subOf(id)) on the caster; this file sees it on the hits:
--   Forge Rhythm   each weapon hit (melee or ranged origin) of the holder adds a stack, 1% damage each, up to 10; stacks in
--                  ChaosNewSpells.STORAGE.stacks, cleared when the timer is gone
--   Blood Oath     the holder's hits deal 12% more
--   Bloodfeast     the holder's hits heal it for 3% of the damage dealt
--   Unbreakable Siege  a Juggernaut's damage taken over the last 10 s, as per mille of its maximum health, in STORAGE.base + 3 and
--                  the second of the last write in base + 4 (the spell reads them: up to +40% at half the health taken)
-- Numbers: new_spells_warrior_config.lua. The auras and debuffs are new_spells_effects.lua (the shared engine side).
dofile('data/scripts/chaos/new_spells_config.lua')
ChaosNewSpells.load()

local N = ChaosNewSpells
local EVENT = "ChaosWarriorLineHit"
local SELF = "ChaosWarriorLineTaken"
local JUGGERNAUT = N.classes["Juggernaut"].voc
local ABSORBED, ABSORBED_AT = N.STORAGE.base + 3, N.STORAGE.base + 4

local function spec(key)
	return N.spells[key]
end

local function holds(player, key)
	local s = spec(key)
	return s and player:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, N.subOf(s.id)) ~= nil
end

local function scale(v, f)
	if v == 0 then
		return 0
	end
	local s = v < 0 and -1 or 1
	return s * math.floor(math.abs(v) * f + 0.5)
end

-- the damage factor of a holder's hit (pure: tests call it with a fake player)
function ChaosWarriorLineFactor(player, origin)
	local f = 1
	local forge = spec("forge_rhythm")
	if forge then
		if holds(player, "forge_rhythm") then
			local stacks = math.max(0, player:getStorageValue(N.STORAGE.stacks))
			f = f * (1 + forge.stackPct * stacks)
			if origin == ORIGIN_MELEE or origin == ORIGIN_RANGED then
				player:setStorageValue(N.STORAGE.stacks, math.min(forge.maxStacks, stacks + 1))
			end
		elseif player:getStorageValue(N.STORAGE.stacks) > 0 then
			player:setStorageValue(N.STORAGE.stacks, 0)
		end
	end
	local oath = spec("blood_oath")
	if oath and holds(player, "blood_oath") then
		f = f * (1 + oath.damageBonus)
	end
	return f
end

-- --------------------------------------------------------------------------------- the hits a holder deals
local hit = CreatureEvent(EVENT)
function hit.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if primaryType == COMBAT_HEALING or not attacker or not attacker:isPlayer() or attacker == creature then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	local player = attacker:getPlayer()
	local ok, f = pcall(ChaosWarriorLineFactor, player, origin)
	if ok and f ~= 1 then
		primaryDamage, secondaryDamage = scale(primaryDamage, f), scale(secondaryDamage, f)
	end
	local feast = spec("bloodfeast")
	if feast and holds(player, "bloodfeast") then
		local dealt = math.abs(primaryDamage) + math.abs(secondaryDamage)
		if dealt > 0 and Chaos and Chaos.heal then
			Chaos.heal(player, dealt * feast.leechShare)
		end
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
hit:type("healthchange")
hit:register()

-- --------------------------------------------------------------------------------- what a Juggernaut takes
local taken = {}
local function noteTaken(player, amount)
	local id = player:getId()
	local now = os.time()
	local list = taken[id] or {}
	taken[id] = list
	list[#list + 1] = {now, amount}
	local window = (spec("unbreakable_siege") or {}).absorbWindowS or 10
	local sum, keep = 0, {}
	for _, e in ipairs(list) do
		if now - e[1] <= window then
			keep[#keep + 1] = e
			sum = sum + e[2]
		end
	end
	taken[id] = keep
	local max = math.max(1, player:getMaxHealth())
	player:setStorageValue(ABSORBED, math.floor(sum * 1000 / max))
	player:setStorageValue(ABSORBED_AT, now)
end

local takenEv = CreatureEvent(SELF)
function takenEv.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if primaryType ~= COMBAT_HEALING and creature:isPlayer() and creature:getVocation():getId() == JUGGERNAUT then
		local amount = math.abs(primaryDamage) + math.abs(secondaryDamage)
		if amount > 0 then
			pcall(noteTaken, creature:getPlayer(), amount)
		end
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
takenEv:type("healthchange")
takenEv:register()

local function warriorLine(player)
	local voc = player:getVocation():getId()
	for _, name in ipairs({"Warrior", "Juggernaut", "Berserker"}) do
		if N.classes[name].voc == voc then
			return true
		end
	end
	return false
end

local login = CreatureEvent("ChaosWarriorLineLogin")
function login.onLogin(player)
	if warriorLine(player) then
		player:registerEvent(SELF)
		player:registerEvent("ChaosWarriorLineLogout")
		player:setStorageValue(N.STORAGE.stacks, 0)
	end
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosWarriorLineLogout")
function logout.onLogout(player)
	taken[player:getId()] = nil
	return true
end
logout:type("logout")
logout:register()

-- a monster a Warrior-line player attacks gets the hit hook once
local targetCb = EventCallback
targetCb.onTargetCombat = function(creature, target)
	if creature and target and creature:isPlayer() and target:isMonster() and next(N.spells) and warriorLine(creature) then
		if Chaos and Chaos.registerOnce then
			Chaos.registerOnce(target, EVENT)
		else
			target:registerEvent(EVENT)
		end
	end
	return RETURNVALUE_NOERROR
end
targetCb:register(6)
