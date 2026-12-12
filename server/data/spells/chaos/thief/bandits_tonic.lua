-- Bandit's Tonic (heal): you drink and heal level + magic level x 30 + 8% of your maximum health (+-10%); the poison on you ends.
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key banditstonic in data/scripts/chaos/new_spells_thief_config.lua).
-- _newthief.lua NewThief.heal.
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	player:removeCondition(CONDITION_POISON)
	return NewThief.heal(player, 'banditstonic', 1)
end
