-- new_spells_ranger.lua: the engine side of the supports of the Ranger line's new spells (O982 lot 2, docs/NOVAS_MAGIAS.md 8).
-- The spells run in the spells Lua state (data/spells/chaos/_new_spells_ranger.lua) and leave a timer condition
-- (CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, sub id ChaosNewSpells.subOf(id)) on the caster; this file sees it:
--   Hunter's Vigil     the party round the holder (radius of the spec) carries distance skill x distancePercent / 100
--   Sight of the Hunt  the party round the holder carries critPoints of critical hit chance
--   Pack Bond          the party round the holder carries the line's wolf bonus (ChaosClasses.wolfFactor x 1 + wolfBonus)
--   Quiver of Dawn     each basic attack (melee or ranged origin) of the holder adds a holy spark of `spark` x the hit
--   Feral Fury         the holder's wolves hit x 1 + wolfBonus (ChaosClasses.wolfFactor)
-- The carrier is CONDITION_ATTRIBUTES, CONDITIONID_DEFAULT, the same sub id, renewed every second for CARRIER_MS; it ends a
-- moment after the member leaves the radius or the aura ends. The core's own aura kinds (damage dealt) are
-- new_spells_effects.lua. Numbers: new_spells_ranger_config.lua.
dofile('data/scripts/chaos/new_spells_config.lua')
ChaosNewSpells.load()

local N = ChaosNewSpells
local EVENT = "ChaosRangerLineHit"
local THINK_MS = 1000
local CARRIER_MS = 2500
local LINE = {"Ranger", "Deadeye", "Beastmaster"}

ChaosRangerLine = ChaosRangerLine or {}
local L = ChaosRangerLine

local function spec(key)
	return N.spells[key]
end

local function holds(creature, key, conditionId)
	local s = spec(key)
	return s ~= nil and creature:getCondition(CONDITION_ATTRIBUTES, conditionId or CONDITIONID_COMBAT, N.subOf(s.id)) ~= nil
end

local function rangerLine(player)
	local voc = player:getVocation():getId()
	for _, name in ipairs(LINE) do
		local c = N.classes[name]
		if c and c.voc == voc then
			return true
		end
	end
	return false
end

-- the carrier a member of the aura holds: the parameters of each aura (pure: tests read it)
function L.carrierParams(key)
	local s = spec(key)
	if not s then
		return nil
	end
	if key == "hunters_vigil" then
		return {[CONDITION_PARAM_SKILL_DISTANCEPERCENT] = s.distancePercent or 104}
	elseif key == "sight_of_the_hunt" then
		return {[CONDITION_PARAM_SPECIALSKILL_CRITICALHITCHANCE] = s.critPoints or 2}
	end
	return {}
end

local function carry(member, key)
	local s = spec(key)
	local c = Condition(CONDITION_ATTRIBUTES, CONDITIONID_DEFAULT)
	c:setParameter(CONDITION_PARAM_SUBID, N.subOf(s.id))
	c:setParameter(CONDITION_PARAM_TICKS, CARRIER_MS)
	for param, value in pairs(L.carrierParams(key) or {}) do
		c:setParameter(param, value)
	end
	member:addCondition(c)
end

-- who an aura of the holder covers: the holder and the members of its party within the radius, same floor
function L.covered(holder, radius)
	local out = {holder}
	local party = holder:getParty()
	if not party then
		return out
	end
	local hp = holder:getPosition()
	local members = party:getMembers() or {}
	members[#members + 1] = party:getLeader()
	for _, m in ipairs(members) do
		if m and m ~= holder and m:getHealth() > 0 then
			local p = m:getPosition()
			if p.z == hp.z and math.max(math.abs(p.x - hp.x), math.abs(p.y - hp.y)) <= radius then
				out[#out + 1] = m
			end
		end
	end
	return out
end

function L.think()
	for _, pl in ipairs(Game.getPlayers()) do
		for _, key in ipairs({"hunters_vigil", "sight_of_the_hunt", "pack_bond"}) do
			local s = spec(key)
			if s and holds(pl, key) then
				for _, m in ipairs(L.covered(pl, s.radius or 4)) do
					carry(m, key)
				end
			end
		end
	end
	return true
end

local think = GlobalEvent("ChaosRangerLineAuras")
function think.onThink(interval)
	local ok, err = pcall(L.think)
	if not ok then
		print("[ChaosRangerLine] " .. tostring(err))
	end
	return true
end
think:interval(THINK_MS)
think:register()

-- --------------------------------------------------------------------------------- the wolf bonus
function L.wolfBonus(player)
	if not player or not player.getCondition then
		return 1
	end
	local f = 1
	local bond, fury = spec("pack_bond"), spec("feral_fury")
	if bond and holds(player, "pack_bond", CONDITIONID_DEFAULT) then
		f = f * (1 + bond.wolfBonus)
	end
	if fury and holds(player, "feral_fury") then
		f = f * (1 + fury.wolfBonus)
	end
	return f
end

if not (ChaosWrapChain and ChaosWrapChain.wrap) then
	dofile("data/scripts/chaos/wrapchain_core.lua")
end
local function patchWolves()
	-- ChaosWrapChain, the same flag in both files: once, also after a /reload of classes.lua
	ChaosWrapChain.wrap(ChaosClasses, "wolfFactor", "rangernew", function(res, player)
		res[1] = res[1] * L.wolfBonus(player)
	end, function(e) print("[ChaosRangerLine] " .. e) end)
end
patchWolves()

local startup = GlobalEvent("ChaosRangerLineStartup")
function startup.onStartup()
	patchWolves()
	return true
end
startup:register()

-- --------------------------------------------------------------------------------- Quiver of Dawn
-- the spark of a basic attack (pure: tests call it); 0 when the holder has no Quiver or the hit is not a basic attack
function L.spark(player, origin, damage)
	local s = spec("quiver_of_dawn")
	if not s or (origin ~= ORIGIN_MELEE and origin ~= ORIGIN_RANGED) or not holds(player, "quiver_of_dawn") then
		return 0
	end
	return math.floor(math.abs(damage) * (s.spark or 0.12) + 0.5)
end

function L.sparkHit(playerId, targetId, amount)
	local player, target = Player(playerId), Creature(targetId)
	if player and target and target:getHealth() > 0 then
		doTargetCombat(player, target, COMBAT_HOLYDAMAGE, -amount, -amount, CONST_ME_HOLYDAMAGE, ORIGIN_SPELL)
	end
end

local hit = CreatureEvent(EVENT)
function hit.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if primaryType ~= COMBAT_HEALING and attacker and attacker:isPlayer() and attacker ~= creature then
		local ok, n = pcall(L.spark, attacker:getPlayer(), origin, math.abs(primaryDamage) + math.abs(secondaryDamage))
		if ok and n > 0 then
			addEvent(L.sparkHit, 0, attacker:getId(), creature:getId(), n)
		end
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
hit:type("healthchange")
hit:register()

-- a monster a Ranger-line player attacks gets the hit hook once
local targetCb = EventCallback
targetCb.onTargetCombat = function(creature, target)
	if creature and target and creature:isPlayer() and target:isMonster() and next(N.spells) and rangerLine(creature) then
		if Chaos and Chaos.registerOnce then
			Chaos.registerOnce(target, EVENT)
		else
			target:registerEvent(EVENT)
		end
	end
	return RETURNVALUE_NOERROR
end
targetCb:register(6)
