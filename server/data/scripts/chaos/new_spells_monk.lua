-- new_spells_monk.lua: the engine side of the Monk line's new auras and buffs (O982 lot 6, docs/NOVAS_MAGIAS.md 8) that the
-- shared hook of new_spells_effects.lua does not apply (it applies damageTaken and damageDealt). Numbers:
-- new_spells_monk_config.lua. The spells (data/spells/chaos/monk|shadowfist|ironsage) only set a timer of sub id
-- ChaosNewSpells.subOf(id); new_spells_effects.lua covers the party of an aura every second (ChaosClassAuras.state); here:
--   dodge  Still Mind: a dodge source of the player defence layer (ChaosPlayerDefenceSources.dodge, percent), and the
--          chance monk_combat.lua adds to the Monk line's own roll when the layer is off (NSM.dodgeChance)
--   crit   Shade Discipline: each second a covered player gets a short CONDITION_ATTRIBUTES of critical chance (points)
--   regen  Mantra of Flowing Chi: every 2 s a covered player heals that share of the maximum health
--   Inner Fire     the "innerfire" source of the player attack speed (ChaosItemMods.setPlayerAttackSpeed), and a chi every
--                  4th weapon or fist hit (NSM.onWeaponHit, called by monk_combat.lua)
--   Iron Body      NSM.takenFactor, read by monk_combat.lua on the damage the caster takes
-- Hollow Momentum lives in the spells' state (MonkSpell.finisher, data/spells/chaos/_monk.lua).
-- The pure parts (NSM.critPoints, NSM.regenAmount, NSM.chiFromHits, NSM.takenFactor) are run by tests/new_spells_monk_test.lua.

if not (ChaosNewSpells and ChaosNewSpells.register) then
	dofile("data/scripts/chaos/new_spells_config.lua")
end
if not (ChaosNewSpells.spells and ChaosNewSpells.spells.still_mind) then
	dofile("data/scripts/chaos/new_spells_monk_config.lua")
end
if not (ChaosClassAuras and ChaosClassAuras.value) then
	dofile("data/scripts/chaos/class_auras_core.lua")
end

ChaosNewMonkSpells = ChaosNewMonkSpells or {}
local NSM = ChaosNewMonkSpells
local N = ChaosNewSpells
local X = ChaosClassAuras

local function spec(key)
	return N.spells[key]
end

local function now()
	return (os.mtime and os.mtime()) or os.time() * 1000
end

-- ------------------------------------------------------------------------------------------------ pure rules
-- the critical chance points of a crit aura value (0.02 -> 2 points)
function NSM.critPoints(value)
	return math.floor((value or 0) * 100 + 0.5)
end

-- the heal of a regen aura tick: value x the maximum health, at least 1 while it is on
function NSM.regenAmount(value, maxHealth)
	if (value or 0) <= 0 then
		return 0
	end
	return math.max(1, math.floor(value * (maxHealth or 0)))
end

-- Inner Fire: the hits counted so far and the hit landing now; returns the new count and the chi it gives (1 every `every`)
function NSM.chiFromHits(count, every)
	count = (count or 0) + 1
	if count >= every then
		return 0, 1
	end
	return count, 0
end

-- Iron Body: the factor on the damage a player takes (1 without the buff)
function NSM.takenFactor(hasIronBody)
	if not hasIronBody then
		return 1
	end
	return 1 - spec("iron_body").reduction
end

-- ------------------------------------------------------------------------------------------------ engine
local function hasTimer(creature, key)
	return creature:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, N.subOf(spec(key).id)) ~= nil
end
NSM.hasTimer = hasTimer

-- the dodge chance (0.03 = 3 points) the dodge aura gives a player now
function NSM.dodgeChance(player)
	return X.value(player:getId(), "dodge", now())
end

ChaosPlayerDefenceSources = ChaosPlayerDefenceSources or {dodge = {}, onDodge = {}}
ChaosPlayerDefenceSources.dodge.newAuraDodge = function(player)
	return 100 * NSM.dodgeChance(player)
end

function NSM.ironBody(player)
	return NSM.takenFactor(hasTimer(player, "iron_body"))
end

NSM.hits = NSM.hits or {}
function NSM.onWeaponHit(player)
	if not hasTimer(player, "inner_fire") then
		NSM.hits[player:getId()] = nil
		return
	end
	local count, chi = NSM.chiFromHits(NSM.hits[player:getId()], spec("inner_fire").chiEvery)
	NSM.hits[player:getId()] = count
	if chi > 0 and ChaosMonk then
		ChaosMonk.addChi(player, chi)
	end
end

-- the critical chance of a crit aura: a condition of 1.5 s refreshed each second (sub id: the Shade Discipline timer's + 1000, out
-- of the block of the spell timers)
local CRIT_SUB = N.SUB_BASE + 1000 + spec("shade_discipline").id
local function critTick(player, t)
	local pts = NSM.critPoints(X.value(player:getId(), "crit", t))
	if pts <= 0 then
		return
	end
	local c = Condition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT)
	c:setParameter(CONDITION_PARAM_SUBID, CRIT_SUB)
	c:setParameter(CONDITION_PARAM_TICKS, 1500)
	c:setParameter(CONDITION_PARAM_SPECIALSKILL_CRITICALHITCHANCE, pts)
	player:addCondition(c)
end

-- Inner Fire's attack speed: set while the buff is up, cleared once when it ends
NSM.speedOn = NSM.speedOn or {}
local function speedTick(player)
	local M = ChaosItemMods
	if not (M and M.setPlayerAttackSpeed) then
		return
	end
	local id = player:getId()
	if hasTimer(player, "inner_fire") then
		if not NSM.speedOn[id] then
			NSM.speedOn[id] = true
			pcall(M.setPlayerAttackSpeed, player, "innerfire", spec("inner_fire").attackSpeed)
		end
	elseif NSM.speedOn[id] then
		NSM.speedOn[id] = nil
		pcall(M.setPlayerAttackSpeed, player, "innerfire", 0)
	end
end

local tick = 0
function NSM.think()
	tick = tick + 1
	local t = now()
	local regenEvery = math.max(1, math.floor(spec("mantra_of_flowing_chi").everyMs / 1000))
	for _, player in ipairs(Game.getPlayers()) do
		if player:getHealth() > 0 then
			critTick(player, t)
			speedTick(player)
			if tick % regenEvery == 0 then
				local heal = NSM.regenAmount(X.value(player:getId(), "regen", t), player:getMaxHealth())
				if heal > 0 and player:getHealth() < player:getMaxHealth() then
					if Chaos and Chaos.heal then
						Chaos.heal(player, heal)
					else
						player:addHealth("healing", heal)
					end
				end
			end
		end
	end
	return true
end

local think = GlobalEvent("ChaosNewMonkSpells")
function think.onThink(interval)
	local ok, err = pcall(NSM.think)
	if not ok then
		print("[ChaosNewMonkSpells] " .. tostring(err))
	end
	return true
end
think:interval(1000)
think:register()

local logout = CreatureEvent("ChaosNewMonkSpellsLogout")
function logout.onLogout(player)
	NSM.hits[player:getId()] = nil
	NSM.speedOn[player:getId()] = nil
	return true
end
logout:type("logout")
logout:register()

local login = CreatureEvent("ChaosNewMonkSpellsLogin")
function login.onLogin(player)
	player:registerEvent("ChaosNewMonkSpellsLogout")
	return true
end
login:type("login")
login:register()
