-- Ember Dawn Judgment: a column of holy fire falls on the target, then a ring of radius 3 bursts round it (ultimate).
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key emberdawnjudgment in
-- data/scripts/chaos/new_spells_templar_config.lua). The hit and its shape are the attack kit's; the extras _newspells.lua.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('emberdawnjudgment', creature, variant)
end
