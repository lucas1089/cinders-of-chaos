-- Bastion Ring: a ring of shields round you (radius 2): holy damage, and every monster hit turns on you.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key bastionring in
-- data/scripts/chaos/new_spells_templar_config.lua). The hit and its shape are the attack kit's; the extras _newspells.lua.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('bastionring', creature, variant)
end
