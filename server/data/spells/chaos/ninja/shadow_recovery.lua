-- Shadow Recovery (heal): you heal level / 2 + magic level x 15 + 6% of your maximum health, then 2% each second for 3 s; twice that while hidden (Shadow Veil).
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key shadowrecovery in data/scripts/chaos/new_spells_thief_config.lua).
-- _newthief.lua NewThief.heal; hidden = the Thief line's stealth condition.
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	ChaosSpell.loadClasses()
	local hidden = player:getCondition(CONDITION_INVISIBLE, CONDITIONID_COMBAT, Chaos.classes.subId.stealth) ~= nil
	return NewThief.heal(player, 'shadowrecovery', hidden and NewThief.spec('shadowrecovery').hiddenMult or 1)
end
