-- The shared parts of the new spells of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8): Thief 337-345, Ninja 346-354,
-- Samurai 355-363. Numbers: data/scripts/chaos/new_spells_thief_config.lua (ChaosNewSpells.spells[key]); the attacks are dealt by the
-- attack kit (_attackkit.lua, AttackKit.cast / AttackKit.hit), so the class's school, the weapon share and the skill all apply.
-- Here: the poison and the control a few attacks add, the timers of the auras, buffs and debuffs (sub id ChaosNewSpells.subOf(id):
-- new_spells_effects.lua and thief_combat.lua read them), the heals and the art door with its fallback.
dofile('data/spells/scripts/chaos/_attackkit.lua')
if not ChaosClassAuras then
	dofile('data/scripts/chaos/class_auras_core.lua')
end
if NewThief then
	return
end

NewThief = {}
local T = NewThief
local N = ChaosNewSpells

function T.spec(key)
	return N.spells[key]
end

function T.isBoss(creature)
	local ok, boss = pcall(function() return creature:getType():isBoss() end)
	return ok and boss == true
end

-- the effect of a new spell at a tile: the pair 121 art by name, else the engine effect `fallback`
function T.fx(pos, name, fallback)
	local door = name and AttackKit.newFx()
	if door and door.at(pos, name) then
		return true
	end
	if fallback then
		pos:sendMagicEffect(fallback)
	end
	return false
end

-- a timer condition of a new spell on a creature (the state the effects, the buff bar and the combat hooks read)
function T.timer(creature, spellId, ms)
	local c = Condition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT)
	c:setParameter(CONDITION_PARAM_SUBID, N.subOf(spellId))
	c:setParameter(CONDITION_PARAM_TICKS, ms)
	creature:addCondition(c)
	return c
end

function T.has(creature, spellId)
	return creature:getCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, N.subOf(spellId)) ~= nil
end

-- root / stun / slow on a creature by the one rule of the new debuffs (ChaosClassAuras.control: no player is held, a boss is slowed)
function T.control(target, kind, value, ms)
	local k, v = ChaosClassAuras.control(kind, value, {player = target:isPlayer(), boss = T.isBoss(target)})
	if not k or (v or 0) <= 0 and k == "slow" then
		return false
	end
	if k == "slow" then
		ChaosSpell.slow(target, ms, v)
	else
		ChaosSpell.slow(target, ms, 0.9) -- held in place: nearly no speed for the few hundred ms it lasts
	end
	return true
end

-- the poison of an attack: spec.poison x the mean hit, over spec.poisonTicks ticks of spec.poisonMs (the caster owns it)
function T.poison(player, target, spec, lo, hi)
	local ticks = spec.poisonTicks or 4
	local per = math.floor((spec.poison or 0) * (lo + hi) / 2 / ticks)
	if per <= 0 or not target or target:getHealth() <= 0 then
		return false
	end
	local c = Condition(CONDITION_POISON)
	c:setParameter(CONDITION_PARAM_OWNER, player:getId())
	c:setParameter(CONDITION_PARAM_DELAYED, true)
	c:addDamage(ticks, spec.poisonMs or 1000, -per)
	target:addCondition(c)
	return true
end

-- the enemies a cast's tiles hold now (the kit's rule: monsters, and the players PvP allows)
function T.victims(player, tiles, z)
	return AttackKit.shapeVictims(player, tiles, z)
end

-- the heal of a heal row: level x perLevel + magic level x perMagicLevel + max health x maxHealthShare, +-spread
function T.healRange(player, spec, mult)
	local v = (player:getLevel() * (spec.perLevel or 0) + player:getMagicLevel() * (spec.perMagicLevel or 0)
		+ player:getMaxHealth() * (spec.maxHealthShare or 0)) * (mult or 1)
	local s = spec.spread or 0
	return v * (1 - s), v * (1 + s)
end

-- the ticks of a heal over time: spec.tickShare of the max health every spec.tickMs, spec.ticks times
local function healTick(playerId, share, left, tickMs, fxName)
	local player = Player(playerId)
	if not player or player:getHealth() <= 0 or left <= 0 then
		return
	end
	local v = math.floor(player:getMaxHealth() * share)
	if v > 0 then
		ChaosSpell.healTarget(player, player, v, v, CONST_ME_NONE)
		T.fx(player:getPosition(), fxName, nil)
	end
	if left > 1 then
		addEvent(healTick, tickMs, playerId, share, left - 1, tickMs, fxName)
	end
end

function T.heal(player, key, mult)
	local spec = T.spec(key)
	local lo, hi = T.healRange(player, spec, mult)
	local pos = player:getPosition()
	local drawn = T.fx(pos, spec.nsfx, nil)
	ChaosSpell.healTarget(player, player, lo, hi, drawn and CONST_ME_NONE or CONST_ME_MAGIC_BLUE)
	if spec.ticks and spec.tickShare then
		addEvent(healTick, spec.tickMs or 1000, player:getId(), spec.tickShare * (mult or 1), spec.ticks, spec.tickMs or 1000,
			spec.nsfx)
	end
	return true
end

-- a support spell's timer on the caster (an aura or a buff) and its art
function T.selfTimer(creature, key, fallback)
	local player = creature:getPlayer()
	local spec = T.spec(key)
	if not player or not spec then
		return false
	end
	T.timer(player, spec.id, spec.durationMs)
	T.fx(player:getPosition(), spec.nsfx, fallback)
	return true
end

-- the target of a targeted support spell, or a cancel
function T.target(player, variant)
	local target = ChaosSpell.targetOf(variant)
	if not target or target == player then
		ChaosSpell.cancel(player, RETURNVALUE_YOUCANONLYUSEITONCREATURES)
		return nil
	end
	if not ChaosSpell.canAttack(player, target) then
		ChaosSpell.cancel(player, RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER)
		return nil
	end
	return target
end

-- a debuff on a creature: its timer (new_spells_effects.lua enters it in the cap on the next hit) and its art
function T.debuff(player, target, spec)
	ChaosSpell.debuffTimer(player, target, spec)
	T.fx(target:getPosition(), spec.nsfx, CONST_ME_SMALLCLOUDS)
end

return T
