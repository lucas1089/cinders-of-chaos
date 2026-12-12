-- Rising Draw: the blade leaves the sheath upward and lifts the target (range 2): a weapon strike, the target held 0.3 s (a boss:
-- slowed; a player: never held).
--
-- A new spell of the Samurai (O982 lot 4; key risingdraw in new_spells_thief_config.lua): the strike of the attack kit, the lift
-- through ChaosClassAuras.control (_newthief.lua).
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local target = ChaosSpell.targetOf(variant)
	if not AttackKit.cast('risingdraw', creature, variant) then
		return false
	end
	if player and target and target ~= player and target:getHealth() > 0 then
		NewThief.control(target, "stun", 1, NewThief.spec('risingdraw').stun)
	end
	return true
end
