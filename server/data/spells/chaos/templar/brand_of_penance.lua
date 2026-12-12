-- Brand of Penance (debuff): the enemies within 2 sqm deal 12% less damage for 8 s (all new debuffs together at most -25%).
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key brandofpenance in
-- data/scripts/chaos/new_spells_templar_config.lua). The timer on each enemy; new_spells_effects.lua enters it in the cap (axis damageDealt).
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewTemplar.debuffAround(creature, 'brandofpenance')
end
