-- Sentinel's Oath (buff): for 12 s 15% of the melee damage you take is struck back on the attacker as holy damage.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key sentinelsoath in
-- data/scripts/chaos/new_spells_templar_config.lua). The timer on the caster; templar_combat.lua deals the answer.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewTemplar.selfTimer(creature, 'sentinelsoath', CONST_ME_HOLYAREA)
end
