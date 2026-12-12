-- Caltrop Scatter: iron caltrops on the 3x3 round the target for 4 s; every second they cut what stands there, and the
-- enemies there when they fall are slowed 30% for 4 s.
--
-- A new spell of the Thief line (O982 lot 4; key caltropscatter in new_spells_thief_config.lua): a zone of the attack kit
-- (spell_shapes_core.lua), the slow through ChaosClassAuras.control (_newthief.lua).
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local target = ChaosSpell.targetOf(variant)
	if not AttackKit.cast('caltropscatter', creature, variant) then
		return false
	end
	if player and target and target ~= player then
		local spec = NewThief.spec('caltropscatter')
		local c = target:getPosition()
		for _, v in ipairs(NewThief.victims(player, ChaosSpellShapes.disc(c.x, c.y, spec.radius), c.z)) do
			NewThief.control(v, "slow", spec.slow.value, spec.slow.ms)
		end
	end
	return true
end
