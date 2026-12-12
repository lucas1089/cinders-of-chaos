-- Falling Petal Counter: a guard of 1.5 s. Struck in the guard, you cut everything round you (radius 1) twice at once; with no
-- strike, one cut when the guard ends. Petals fall.
--
-- A new spell of the Samurai (O982 lot 4; key fallingpetalcounter in new_spells_thief_config.lua). The guard is a timer of the
-- spell on the caster; data/scripts/chaos/thief_combat.lua marks the struck guard in the storage of the new spells
-- (ChaosNewSpells.STORAGE.base + 3) and this cast looks every spec.counter.checkMs; the cuts are AttackKit.shapeStep (the kit hit).
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

local function cut(playerId, z, lo, hi, centre)
	local spec = NewThief.spec('fallingpetalcounter')
	AttackKit.shapeStep(playerId, 'fallingpetalcounter', {atMs = 0, tiles = ChaosSpellShapes.disc(centre.x, centre.y, spec.radius),
		mult = 1}, z, lo, hi, CONST_ME_DRAWBLOOD)
end

local function watch(playerId, waited, lo, hi)
	local player = Player(playerId)
	if not player or player:getHealth() <= 0 then
		return
	end
	local spec = NewThief.spec('fallingpetalcounter')
	local key = ChaosNewSpells.STORAGE.base + 3
	local pos = player:getPosition()
	if (player:getStorageValue(key) or 0) > 0 then
		player:setStorageValue(key, 0)
		player:removeCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, ChaosNewSpells.subOf(spec.id))
		for i = 0, spec.counter.cuts - 1 do
			addEvent(cut, i * 150, playerId, pos.z, lo, hi, pos)
		end
		return
	end
	if waited >= spec.delayMs then
		player:removeCondition(CONDITION_ATTRIBUTES, CONDITIONID_COMBAT, ChaosNewSpells.subOf(spec.id))
		cut(playerId, pos.z, lo, hi, pos)
		return
	end
	addEvent(watch, spec.counter.checkMs, playerId, waited + spec.counter.checkMs, lo, hi)
end

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local spec = NewThief.spec('fallingpetalcounter')
	if not player or not spec then
		return false
	end
	player:setStorageValue(ChaosNewSpells.STORAGE.base + 3, 0)
	NewThief.timer(player, spec.id, spec.delayMs + 500)
	local pos = player:getPosition()
	for _, t in ipairs(ChaosSpellShapes.disc(pos.x, pos.y, spec.radius)) do
		NewThief.fx(Position(t[1], t[2], pos.z), spec.nswarn, nil)
	end
	pos:sendMagicEffect(CONST_ME_BLOCKHIT)
	local lo, hi = AttackKit.values(player, spec)
	addEvent(watch, spec.counter.checkMs, player:getId(), spec.counter.checkMs, lo, hi)
	return true
end
