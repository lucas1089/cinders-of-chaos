-- Guardian's Lance: a lance of light 3 sqm in a line toward the target; holy damage, and each monster hit is pushed one tile back.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key guardianslance in
-- data/scripts/chaos/new_spells_templar_config.lua). The hit and its shape are the attack kit's; the extras _newspells.lua.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('guardianslance', creature, variant)
end
