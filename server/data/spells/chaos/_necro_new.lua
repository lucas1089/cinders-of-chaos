-- Shared cast of the Necromancer line's new spells (O982 lot 5, docs/NOVAS_MAGIAS.md 8): Necromancer 364-372, Lich 373-381,
-- Bone Lord 382-390. Each script is three lines:
--   dofile('data/spells/scripts/chaos/_necro_new.lua')
--   function onCastSpell(creature, variant, isHotkey) return NecroNew.cast('<key>', creature, variant) end
-- Numbers: data/scripts/chaos/new_spells_necromancer_config.lua. Attacks go through the attack kit (_attackkit.lua: the shapes of
-- spell_shapes_core.lua, the necro school's hit); this file adds what a spell does beyond its hit: Grave Hand's root, Frost Wraith
-- Bolt's slow, Requiem of the Hollow's corpses, Skeletal Volley's bones, Marrow Quake round the golem. Auras and debuffs leave the
-- timer condition new_spells_effects.lua reads (sub id ChaosNewSpells.subOf(id)); buffs the timer necro_lib.lua reads; heals heal.
-- Root and stun hold no player and no boss (ChaosClassAuras.control: a boss is slowed).
dofile('data/spells/scripts/chaos/_attackkit.lua')
dofile('data/spells/scripts/chaos/_necro.lua')
if not ChaosClassAuras then
	dofile('data/scripts/chaos/class_auras_core.lua')
end
if not ChaosNecroNewCore then
	dofile('data/scripts/chaos/new_spells_necro_core.lua')
end
if NecroNew then
	return
end

NecroNew = {}
local A = AttackKit
local NS = ChaosNewSpells
local X = ChaosClassAuras
local K = ChaosNecroNewCore
local L = ChaosNecro

local function spec(key)
	return NS.spells[key]
end
NecroNew.spec = spec

-- the art of a new spell at pos (pair 121), else the line's older effect `fallback` (a chaos fx name)
local function art(pos, s, fallback, stock)
	local door = A.newFx and A.newFx()
	if door and s.nsfx and door.at(pos, s.nsfx) then
		return
	end
	ChaosSpell.fx(pos, fallback, stock or CONST_ME_MORTAREA)
end
NecroNew.art = art

local function timer(creature, s, ms)
	local c = Condition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT)
	c:setParameter(CONDITION_PARAM_SUBID, NS.subOf(s.id))
	c:setParameter(CONDITION_PARAM_TICKS, ms or s.durationMs)
	creature:addCondition(c)
end
NecroNew.timer = timer

local function isBoss(creature)
	if not creature:isMonster() then
		return false
	end
	local ok, b = pcall(function()
		local mt = creature:getType()
		return mt and ((mt.isBoss and mt:isBoss()) or (mt.isRewardBoss and mt:isRewardBoss()))
	end)
	return ok and b or false
end

-- a root (ms) or a slow (value 0-1 for ms) by the rules of ChaosClassAuras.control
local function control(target, kind, value, ms)
	if not target or target:isRemoved() or target:getHealth() <= 0 then
		return
	end
	local k, v = X.control(kind, value, {player = target:isPlayer(), boss = isBoss(target)})
	if k == "root" or k == "stun" then
		ChaosSpell.slow(target, ms, 0.95)
	elseif k == "slow" and v > 0 then
		ChaosSpell.slow(target, ms, v)
	end
end
NecroNew.control = control

-- ------------------------------------------------------------------------------------------------------- attacks
local function graveHandRoot(casterId, targetId, key)
	local s = spec(key)
	local target = Creature(targetId)
	if s and target then
		control(target, "root", 1, s.root)
	end
end
NecroNew.graveHandRoot = graveHandRoot

-- Requiem of the Hollow: the corpses in its radius are eaten (mist), each one +corpseBonus, at most corpseMax
local function requiem(key, player, variant, s)
	local pos = player:getPosition()
	local n = 0
	local ok, list = pcall(L.usableCorpses, player, pos, s.corpseRadius, s.corpseMax)
	if ok and list then
		for _, c in ipairs(list) do
			n = n + 1
			pcall(L.consumeCorpse, c)
			art(c.pos, s, "blood_nova")
		end
	end
	local cast = {}
	for k, v in pairs(s) do
		cast[k] = v
	end
	cast.scale = (s.scale or 1) * K.corpseFactor(n)
	return A.castShape(key, player, variant, cast, CONST_ME_MORTAREA)
end

-- Marrow Quake: the ring round the Bone Golem when one stands, else round the caster
local function marrowQuake(key, player, variant, s)
	local golem = L.minions(player, "golem")[1]
	if not golem then
		return A.cast(key, player, variant)
	end
	local origin = golem.creature:getPosition()
	local lo, hi = A.values(player, s)
	local tiles = ChaosSpellShapes.disc(origin.x, origin.y, s.radius)
	art(origin, s, s.fx, CONST_ME_GROUNDSHAKER)
	for _, c in ipairs(A.shapeVictims(player, tiles, origin.z)) do
		A.hit(player, c, s, lo, hi, CONST_ME_HITAREA)
	end
	return true
end

function NecroNew.attack(key, creature, variant)
	local player = creature:getPlayer()
	local s = spec(key)
	if not player or not s then
		return false
	end
	if s.slot == "A5" and s.corpseBonus then
		return requiem(key, player, variant, s)
	end
	if s.aroundGolem then
		return marrowQuake(key, player, variant, s)
	end
	local target = ChaosSpell.targetOf(variant)
	local done = A.cast(key, creature, variant)
	if not done or not target or target == player then
		return done
	end
	if s.root and s.shape == "delayed" then
		-- Grave Hand: the hand holds what it caught when it rises
		addEvent(graveHandRoot, s.delayMs, player:getId(), target:getId(), key)
	elseif s.slow and s.slowMs then
		control(target, "slow", s.slow, s.slowMs) -- Frost Wraith Bolt
	end
	if key == "skeletal_volley" then
		-- every skeleton of the Bone Lord throws a bone at the target (the look of the hit; the hit is the spell's)
		local door = A.newFx and A.newFx()
		local tpos = target:getPosition()
		for _, m in ipairs(L.minions(player, "skeleton")) do
			local from = m.creature:getPosition()
			if not (door and door.shoot(from, tpos, s.nsshot)) then
				ChaosSpell.vshoot(from, tpos, s.shot, s.shot, CONST_ANI_WHIRLWINDSWORD)
			end
		end
	end
	return done
end

-- ---------------------------------------------------------------------------------------------- aura, buff, debuff
function NecroNew.aura(key, creature)
	local player = creature:getPlayer()
	local s = spec(key)
	if not player or not s then
		return false
	end
	timer(player, s)
	art(player:getPosition(), s, "necro_seal", CONST_ME_MAGIC_RED)
	return true
end

function NecroNew.buff(key, creature)
	local player = creature:getPlayer()
	local s = spec(key)
	if not player or not s then
		return false
	end
	if s.healthCost then
		-- Dark Pact: the price in health first (never the last point)
		local cost = K.pactCost(player:getHealth())
		if cost > 0 then
			player:addHealth("physical", -cost)
		end
	end
	if s.maxStacks then
		player:setStorageValue(NS.STORAGE.stacks, 0) -- Soul Harvest starts empty
	end
	timer(player, s)
	if s.minionHealth then
		-- Calcify: the minions grow for the buff's time, then shrink back
		for _, m in ipairs(L.minions(player)) do
			local c = m.creature
			local before = c:getMaxHealth()
			c:setMaxHealth(K.calcifyHealth(before))
			L.heal(c, c:getMaxHealth() - before)
			art(c:getPosition(), s, "bone_aura", CONST_ME_BLOCKHIT)
			addEvent(NecroNew.uncalcify, s.durationMs, c:getId(), before)
		end
	end
	art(player:getPosition(), s, "necro_seal", CONST_ME_MAGIC_RED)
	return true
end

function NecroNew.uncalcify(id, before)
	local c = Creature(id)
	if c and not c:isRemoved() and c:getMaxHealth() > before then
		c:setMaxHealth(before) -- the engine holds the health at most the maximum
	end
end

local function debuffOne(player, target, s)
	if target:isMonster() then
		ChaosSpell.debuffTimer(player, target, s)
		-- the hook of new_spells_effects.lua reads the timer on the monster's next hit or the next hit it takes
		if Chaos and Chaos.registerOnce then
			Chaos.registerOnce(target, "ChaosNewSpellsHealth")
		end
	end
	if s.root then
		control(target, "root", 1, s.root)
	elseif s.axis == "slow" then
		control(target, "slow", s.value, s.durationMs)
	end
	if s.slow then
		control(target, "slow", s.slow, s.durationMs)
	end
	art(target:getPosition(), s, "necro_skull", CONST_ME_SMALLCLOUDS)
end

function NecroNew.debuff(key, creature, variant)
	local player = creature:getPlayer()
	local s = spec(key)
	if not player or not s then
		return false
	end
	local target = NecroSpell.target(player, variant)
	if not target then
		return false
	end
	if (s.radius or 0) > 0 then
		for _, e in ipairs(L.enemiesAround(player, target:getPosition(), s.radius, true)) do
			debuffOne(player, e, s)
		end
		if not ChaosSpell.isEnemy(player, target) then
			debuffOne(player, target, s)
		end
	else
		debuffOne(player, target, s)
	end
	return true
end

-- ---------------------------------------------------------------------------------------------------------- heals
function NecroNew.heal(key, creature)
	local player = creature:getPlayer()
	local s = spec(key)
	if not player or not s then
		return false
	end
	local pos = player:getPosition()
	local corpse = false
	if s.corpseRadius then
		-- Corpse Feast: the nearest usable corpse is eaten; the mist goes from it to the caster
		local ok, list = pcall(L.usableCorpses, player, pos, s.corpseRadius, 1)
		local c = ok and list and list[1]
		if c then
			corpse = true
			pcall(L.consumeCorpse, c)
			art(c.pos, s, "necro_skull")
		end
	end
	local lo, hi = K.heal(key, player:getLevel(), player:getMagicLevel(), player:getMaxHealth(), corpse)
	ChaosSpell.healTarget(player, player, lo, hi, CONST_ME_MAGIC_GREEN)
	if s.minionPct then
		for _, m in ipairs(L.minions(player, s.minionKind)) do
			local c = m.creature
			local v = K.minionHeal(key, c:getMaxHealth())
			if v > 0 then
				L.heal(c, v)
				art(c:getPosition(), s, "necro_skull")
			end
		end
	end
	art(pos, s, "necro_skull")
	return true
end

-- --------------------------------------------------------------------------------------------------------- dispatch
function NecroNew.cast(key, creature, variant)
	local s = spec(key)
	if not s then
		return false
	end
	if s.slot == "aura" then
		return NecroNew.aura(key, creature)
	elseif s.slot == "buff" then
		return NecroNew.buff(key, creature)
	elseif s.slot == "debuff" then
		return NecroNew.debuff(key, creature, variant)
	elseif s.slot == "heal" then
		return NecroNew.heal(key, creature)
	end
	return NecroNew.attack(key, creature, variant)
end

return NecroNew
