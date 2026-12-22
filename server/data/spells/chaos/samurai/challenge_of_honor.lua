-- Challenge of Honor (debuff): a red seal on one enemy; a monster turns on you and deals 10% less damage for 8 s.
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key challengeofhonor in data/scripts/chaos/new_spells_thief_config.lua).
-- The timer on the target; new_spells_effects.lua enters it in the cap (axis damageDealt).
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local spec = NewThief.spec('challengeofhonor')
	local target = player and NewThief.target(player, variant)
	if not target then
		return false
	end
	NewThief.debuff(player, target, spec)
	if spec.taunt and target:isMonster() and not target:getMaster() then
		target:selectTarget(player)
	end
	return true
end
