-- Smoke Serpent: a serpent of green smoke winds 5 tiles toward the target, bending after it; earth damage and a poison on every
-- enemy it passes.
--
-- A new spell of the Ninja (O982 lot 4; key smokeserpent in new_spells_thief_config.lua): a bending beam of the attack kit, the
-- poison of _newthief.lua on what the beam holds when it is cast.
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local target = ChaosSpell.targetOf(variant)
	local spec = NewThief.spec('smokeserpent')
	local hit = {}
	if player and target and target ~= player then
		local pos = player:getPosition()
		hit = NewThief.victims(player, ChaosSpellShapes.bend(pos, target:getPosition(), spec.length), pos.z)
	end
	if not AttackKit.cast('smokeserpent', creature, variant) then
		return false
	end
	local lo, hi = AttackKit.values(player, spec)
	for _, v in ipairs(hit) do
		NewThief.poison(player, v, spec, lo, hi)
	end
	return true
end
